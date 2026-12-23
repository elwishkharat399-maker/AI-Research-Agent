"""The original parser/retriever remains the canonical implementation."""
from dataclasses import asdict
from pathlib import PurePath
from uuid import uuid4
from research_agent.core import pdf_sources, Source, retrieve


def parse_document(data, filename):
    name = PurePath(filename.replace('\\','/')).name[:200]
    sources = pdf_sources(data, name)
    return {'id':str(uuid4()), 'name':name, 'indexed_pages':len(sources),
            'pages':[{'location':s.location, 'excerpt':s.text[:1200]} for s in sources]}, sources


def register_document(session, document, sources):
    if session['status'] != 'draft' or session['chat_busy']:
        raise ValueError('Start a new research session to change its documents.')
    if len(session['documents']) >= 5:
        raise ValueError('Upload at most five PDFs per session.')
    start = len(session['pdf_sources'])
    for index, source in enumerate(sources, start+1):
        source.id = f'S{index}'
        session['pdf_sources'].append(asdict(source))
    session['documents'].append(document)
    # A changed PDF corpus must not inherit a conversation about older evidence.
    session['chat'] = []


def remove_document(session, document_id):
    """Remove a draft document and rebuild page IDs, including older stored drafts."""
    if session['status'] != 'draft' or session['chat_busy']:
        raise ValueError('Documents can only be removed from an idle draft session.')
    if not any(d['id'] == document_id for d in session['documents']):
        raise ValueError('Document not found in this session.')
    remaining, pages, offset = [], [], 0
    for document in session['documents']:
        count = document['indexed_pages']
        if document['id'] != document_id:
            remaining.append(document)
            pages.extend(session['pdf_sources'][offset:offset + count])
        offset += count
    for index, page in enumerate(pages, 1):
        page['id'] = f'S{index}'
    session.update(documents=remaining, pdf_sources=pages, chat=[])
