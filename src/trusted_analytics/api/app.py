"""API HTTP (FastAPI).

Executar:  uvicorn --factory trusted_analytics.api.app:create_app --host 127.0.0.1

Segurança: se a variável API_KEY estiver definida, /ask, /approve, /status, /insights e /examples exigem o
cabeçalho X-API-Key. Não há limite de taxa: para expor além do localhost, coloque a API atrás
de um proxy com rate limit e TLS.
"""

from __future__ import annotations

import logging
import os
import secrets
import threading

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from ..semantic import Catalog
from .service import AgentService

log = logging.getLogger(__name__)


class AskRequest(BaseModel):
    # O limite de negócio (500 caracteres) é do guardrail de entrada, que responde de forma
    # amigável; aqui só protegemos a API contra payloads gigantes.
    question: str = Field(min_length=1, max_length=2000)
    require_approval: bool = False


class ApproveRequest(BaseModel):
    thread_id: str = Field(min_length=1, max_length=64)
    approve: bool


_instance: AgentService | None = None
_lock = threading.Lock()


def _service() -> AgentService:
    global _instance
    if _instance is None:
        with _lock:
            if _instance is None:
                _instance = AgentService.from_env()
    return _instance


def get_service() -> AgentService:
    try:
        return _service()
    except Exception as exc:
        log.exception("Falha ao iniciar o serviço")
        raise HTTPException(503, "Serviço indisponível. Verifique a configuração do servidor.") from exc


def require_api_key(x_api_key: str | None = Header(default=None)) -> None:
    expected = os.environ.get("API_KEY")
    if expected and not (x_api_key and secrets.compare_digest(x_api_key, expected)):
        raise HTTPException(401, "API key ausente ou inválida.")


def create_app() -> FastAPI:
    app = FastAPI(title="Trusted Analytics Agent", version="0.1.0")
    protected = [Depends(require_api_key)]

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    @app.get("/metrics")
    def metrics() -> dict:
        return {
            "metrics": [
                {"name": m.name, "label": m.label, "description": m.description,
                 "dimensions": list(m.dimensions)}
                for m in Catalog.load().list_metrics()
            ]
        }

    @app.get("/status", dependencies=protected)
    def status(svc: AgentService = Depends(get_service)) -> dict:
        return {"provider": svc.provider, "memory_backend": svc.backend}

    @app.get("/examples", dependencies=protected)
    def examples(svc: AgentService = Depends(get_service)) -> dict:
        return {"examples": svc.examples()}

    @app.get("/insights", dependencies=protected)
    def insights(svc: AgentService = Depends(get_service)) -> dict:
        return svc.insights()

    @app.post("/ask", dependencies=protected)
    def ask(req: AskRequest, svc: AgentService = Depends(get_service)) -> dict:
        return svc.ask(req.question, req.require_approval)

    @app.post("/approve", dependencies=protected)
    def approve(req: ApproveRequest, svc: AgentService = Depends(get_service)) -> dict:
        try:
            return svc.approve(req.thread_id, req.approve)
        except KeyError:
            raise HTTPException(404, "Nenhuma execução pendente para esse thread_id.") from None

    return app
