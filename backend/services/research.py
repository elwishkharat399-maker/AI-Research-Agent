import threading
from concurrent.futures import ThreadPoolExecutor
from backend.agents.factory import make_agent, BUDGETS
from backend.services.store import now
from research_agent.core import Source


class ResearchService:
    def __init__(self, store):
        self.store = store
        self.pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix='research')
        self.slots = threading.BoundedSemaphore(6)

    def start(self, request):
        if not self.slots.acquire(blocking=False):
            raise ValueError('Research queue is full. Try again after a job completes.')
        try:
            def queue(data):
                if data['status'] != 'draft' or data['chat_busy']:
                    raise ValueError('This session already has research or an active answer. Start a new session.')
                data.update(topic=request.topic, depth=request.depth, domains=request.domains,
                            status='queued', error=None, chat=[], events=[])
            data = self.store.change(request.session_id, queue)
            self.pool.submit(self._run, request.session_id)
            return data
        except Exception:
            self.slots.release()
            raise

    def _run(self, session_id):
        try:
            data = self.store.change(session_id, lambda d:d.update(status='running'))
            def emit(event):
                def append(d):
                    d['events'].append({**event, 'at':now()})
                    if 'plan' in event:
                        d['plan'] = event['plan']
                self.store.change(session_id, append)
            agent = make_agent(data['mode'], data['depth'], data['domains'], emit)
            result = agent.run(data['topic'], [Source(**s) for s in data['pdf_sources']], **BUDGETS[data['depth']])
            self.store.change(session_id, lambda d:d.update(result=result, status='completed'))
        except Exception as exc:
            message = str(exc) if isinstance(exc, ValueError) else 'Research failed unexpectedly. Check backend configuration and retry in a new session.'
            self.store.change(session_id, lambda d:d.update(status='failed', error=message))
        finally:
            self.slots.release()

    def chat(self, request):
        def claim(data):
            if data['status'] in ('queued', 'running'):
                raise ValueError('Wait for research to finish before asking a follow-up.')
            if data['chat_busy']:
                raise ValueError('An answer is already being generated for this session.')
            data['chat_busy'] = True
        data = self.store.change(request.session_id, claim)
        try:
            result = data['result'] or {}
            sources = [Source(**s) for s in result.get('sources', data['pdf_sources'])]
            agent = make_agent(data['mode'], data['depth'], data['domains'])
            answer = agent.answer(request.question, sources, data['chat'], data['topic'], result.get('report',''))
            evidence = agent.answer_evidence
            messages = [{'role':'user', 'content':request.question},
                        {'role':'assistant','content':answer,'evidence':evidence,'diagnostics':agent.answer_diagnostics}]
            def commit(d):
                d['chat'].extend(messages)
                d['chat_busy'] = False
            self.store.change(request.session_id, commit)
            return messages[-1]
        finally:
            self.store.change(request.session_id, lambda d:d.update(chat_busy=False))

    def close(self):
        self.pool.shutdown(wait=True)
