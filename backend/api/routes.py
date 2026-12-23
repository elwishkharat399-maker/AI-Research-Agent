import json
import os
from typing import Literal
from fastapi import APIRouter, Request, UploadFile, File, Form, HTTPException
from fastapi.responses import Response
from backend.models.schemas import SessionRequest, ResearchRequest, ChatRequest, SaveRequest
from backend.services.store import public_session, summary
from backend.rag.documents import parse_document, register_document, remove_document

router = APIRouter(prefix='/api')

@router.get('/health')
def health():
    return {'status':'ok', 'app':'AI Research Agent', 'version':'2.0.0'}

@router.get('/config')
def config():
    return {'llm_provider':os.getenv('LLM_PROVIDER','ollama'), 'llm_model':os.getenv('LLM_MODEL','llama3.2'),
            'tavily_configured':bool(os.getenv('TAVILY_API_KEY')), 'hosted_key_configured':bool(os.getenv('LLM_API_KEY')),
            'max_documents':5, 'max_pdf_mb':10}

@router.post('/sessions', status_code=201)
def create_session(body: SessionRequest, request: Request):
    return public_session(request.app.state.store.create(body.mode))

@router.get('/research')
def list_research(request: Request, saved: bool=False):
    return [summary(s) for s in request.app.state.store.list() if not saved or s['saved']]

@router.post('/research', status_code=202)
def research(body: ResearchRequest, request: Request):
    return public_session(request.app.state.service.start(body))

@router.get('/research/{session_id}')
def get_research(session_id: str, request: Request):
    return public_session(request.app.state.store.get(session_id))

@router.get('/research/{session_id}/sources')
def get_sources(session_id: str, request: Request):
    data = request.app.state.store.get(session_id)
    return (data['result'] or {}).get('sources',data['pdf_sources'])

@router.get('/research/{session_id}/report')
def get_report(session_id: str, request: Request, format: Literal['markdown','json']='markdown'):
    data = request.app.state.store.get(session_id)
    if data['status'] != 'completed':
        raise HTTPException(409, 'The report is not ready yet.')
    if format=='json':
        payload = json.dumps(public_session(data), indent=2)
        return Response(payload, media_type='application/json', headers={'Content-Disposition':'attachment; filename="research-session.json"'})
    return Response(data['result']['report'], media_type='text/markdown', headers={'Content-Disposition':'attachment; filename="research-report.md"'})

@router.patch('/research/{session_id}')
def save_report(session_id: str, body: SaveRequest, request: Request):
    def update(data):
        if data['status'] != 'completed':
            raise ValueError('Only completed reports can be saved.')
        data['saved'] = body.saved
    return public_session(request.app.state.store.change(session_id, update))

@router.post('/upload', status_code=201)
def upload(request: Request, session_id: str=Form(...), file: UploadFile=File(...)):
    try:
        request.app.state.store.get(session_id)
        name = file.filename or 'document.pdf'
        if not name.lower().endswith('.pdf'):
            raise ValueError('Only PDF documents are supported.')
        data = file.file.read(10*1024*1024+1)
        document, sources = parse_document(data, name)
        session = request.app.state.store.change(session_id, lambda d:register_document(d,document,sources))
        return {'document':document, 'session':public_session(session)}
    finally:
        file.file.close()

@router.post('/chat')
def chat(body: ChatRequest, request: Request):
    return request.app.state.service.chat(body)


@router.delete('/research/{session_id}/documents/{document_id}')
def delete_document(session_id: str, document_id: str, request: Request):
    return public_session(request.app.state.store.change(
        session_id, lambda data: remove_document(data, document_id)))
