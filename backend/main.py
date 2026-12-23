from contextlib import asynccontextmanager
import os
import logging
from pathlib import Path
from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from backend.api.routes import router
from backend.services.store import Store
from backend.services.research import ResearchService
from research_agent.followup import FollowupGroundingError

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / '.env')


def resolve_database_path(db_path=None):
    configured = db_path if db_path is not None else os.getenv('DATABASE_PATH', '').strip()
    path = Path(configured or ROOT / 'data' / 'research.db').expanduser()
    return (path if path.is_absolute() else ROOT / path).resolve()


def create_app(db_path=None):
    @asynccontextmanager
    async def lifespan(app):
        app.state.store = Store(resolve_database_path(db_path))
        logging.getLogger('uvicorn.error').info('SQLite database: %s', app.state.store.path)
        app.state.service = ResearchService(app.state.store)
        yield
        app.state.service.close()

    app = FastAPI(title='AI Research Agent API', version='2.0.0', lifespan=lifespan)
    origins = [s.strip() for s in os.getenv('CORS_ORIGINS','http://localhost:5173,http://127.0.0.1:5173').split(',') if s.strip()]
    app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=['GET','POST','PATCH','DELETE','OPTIONS'], allow_headers=['Content-Type'])
    @app.exception_handler(ValueError)
    async def invalid_request(request: Request, exc: ValueError):
        payload = {'detail':str(exc)}
        if isinstance(exc, FollowupGroundingError):
            payload['diagnostics'] = exc.diagnostics
        return JSONResponse(status_code=400, content=payload)
    @app.exception_handler(KeyError)
    async def not_found(request: Request, exc: KeyError):
        return JSONResponse(status_code=404, content={'detail':'Research session not found.'})
    app.include_router(router)
    return app

app = create_app()
