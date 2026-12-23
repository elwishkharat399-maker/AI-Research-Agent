import hashlib
import json
from dataclasses import asdict
from dotenv import load_dotenv
import streamlit as st
from research_agent.core import Agent, Source, pdf_sources
from research_agent.tools import LLM, WebSearch, DemoLLM, DemoSearch

load_dotenv()
st.set_page_config(page_title='AI Research Agent',page_icon='🔎',layout='wide')
st.title('🔎 AI Research Agent')
st.caption('Plan research • collect evidence • compare findings • ask grounded questions')
with st.sidebar:
    st.header('Research workspace')
    mode = st.radio('Mode',['Offline demo','Live research'])
    st.caption('Live research needs Tavily and a running Ollama model or configured API. See README.md.')
    uploads = st.file_uploader('Add PDF evidence',type=['pdf'],accept_multiple_files=True,key=f"uploads_{st.session_state.get('upload_epoch',0)}")
    st.caption('Up to 5 text PDFs; 10 MB and 100 pages each. No OCR.')
    reset = st.button('Clear workspace')
    st.caption('PDF excerpts are sent to the selected LLM in Live mode. Data is held in this Streamlit server session; downloads are explicit.')
if reset:
    st.session_state['upload_epoch'] = st.session_state.get('upload_epoch',0)+1
    for key in ['result','chat','pdfs','upload_signature']:
        st.session_state.pop(key,None)
    st.rerun()
if st.session_state.get('mode') != mode:
    st.session_state.update(mode=mode,result=None,chat=[])
if mode == 'Offline demo':
    st.warning('OFFLINE DEMO: synthetic search fixtures and deterministic responses. Live research requires switching modes.')
files = uploads or []
signature = tuple((f.name,hashlib.sha256(f.getvalue()).hexdigest()) for f in files)
if signature != st.session_state.get('upload_signature'):
    parsed = []
    if len(files)>5:
        st.error('Upload at most 5 PDFs.')
    else:
        for f in files:
            try:
                parsed.extend(pdf_sources(f.getvalue(),f.name,len(parsed)+1))
            except ValueError as e:
                st.error(f'{f.name}: {e}')
    st.session_state.update(pdfs=parsed,upload_signature=signature,result=None,chat=[])
if st.session_state.get('pdfs'):
    st.success(f"Indexed {len(st.session_state.pdfs)} text pages. You can ask PDF questions immediately.")
agent = Agent(DemoLLM() if mode=='Offline demo' else LLM(),DemoSearch() if mode=='Offline demo' else WebSearch())
with st.form('research'):
    topic = st.text_input('Research topic',placeholder='Example: Applications and limitations of AI in education',max_chars=500)
    run = st.form_submit_button('Start research',type='primary')
if run:
    st.session_state.update(result=None,chat=[])
    with st.status('Researching…',expanded=True) as status:
        agent.emit = lambda event: st.write(f"**{event['stage']}** · {event['detail']}")
        try:
            st.session_state.result = agent.run(topic,st.session_state.get('pdfs',[]))
            status.update(label='Research complete',state='complete',expanded=False)
        except Exception as exc:
            status.update(label='Research could not finish',state='error')
            st.error(str(exc) if isinstance(exc,ValueError) else 'Unexpected error. Check configuration and try again.')
result = st.session_state.get('result')
sources = [Source(**s) for s in result['sources']] if result else st.session_state.get('pdfs',[])
if result:
    report_tab, plan_tab, source_tab = st.tabs(['Research report','Plan & activity','Sources'])
    with report_tab:
        st.markdown(result['report'])
        st.download_button('Download report (.md)',result['report'],'research-report.md','text/markdown')
        st.download_button('Download full research (.json)',json.dumps(result,indent=2),'research-session.json','application/json')
    with plan_tab:
        st.json(result['plan'])
        for event in result['events']:
            st.write(f"**{event['stage']}** · {event['detail']}")
    with source_tab:
        for source in sources:
            with st.expander(f'[{source.id}] {source.title}'):
                st.text(source.location)
                st.text(source.text)
st.subheader('Ask about your research or PDFs')
if not sources:
    st.info('Run research or upload a text PDF to enable questions.')
else:
    with st.expander('Available references'):
        for source in sources:
            st.text(f'[{source.id}] {source.location}')
for m in st.session_state.get('chat',[]):
    with st.chat_message(m['role']):
        st.markdown(m['content'])
question = st.chat_input('Ask a follow-up question',disabled=not bool(sources),max_chars=2000)
if question:
    history = st.session_state.setdefault('chat',[])
    with st.chat_message('user'):
        st.markdown(question)
    try:
        with st.spinner('Retrieving relevant evidence…'):
            answer = agent.answer(question,sources,history,result['topic'] if result else '',result['report'] if result else '')
        history.extend([{'role':'user','content':question},{'role':'assistant','content':answer}])
        with st.chat_message('assistant'):
            st.markdown(answer)
    except ValueError as exc:
        st.error(str(exc))
