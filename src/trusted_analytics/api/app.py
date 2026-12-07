"""API HTTP (FastAPI).

Executar:  uvicorn --factory trusted_analytics.api.app:create_app
"""

from __future__ import annotations

import logging
from functools import lru_cache

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field

from ..semantic import Catalog
from .service import AgentService

log = logging.getLogger(__name__)


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    require_approval: bool = False


class ApproveRequest(BaseModel):
    thread_id: str = Field(min_length=1)
    approve: bool


@lru_cache(maxsize=1)
def _service() -> AgentService:
    return AgentService.from_env()


def get_service() -> AgentService:
    try:
        return _service()
    except Exception as exc:  # LLM sem credencial/modelo, etc.
        log.exception("Falha ao iniciar o serviço")
        raise HTTPException(503, f"Serviço indisponível: {exc}") from exc


def create_app() -> FastAPI:
    app = FastAPI(title="Trusted Analytics Agent", version="0.1.0")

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

    @app.get("/status")
    def status(svc: AgentService = Depends(get_service)) -> dict:
        return {"provider": svc.provider, "memory_backend": svc.backend}

    @app.get("/examples")
    def examples(svc: AgentService = Depends(get_service)) -> dict:
        return {"examples": svc.examples()}

    @app.post("/ask")
    def ask(req: AskRequest, svc: AgentService = Depends(get_service)) -> dict:
        return svc.ask(req.question, req.require_approval)

    @app.post("/approve")
    def approve(req: ApproveRequest, svc: AgentService = Depends(get_service)) -> dict:
        try:
            return svc.approve(req.thread_id, req.approve)
        except KeyError:
            raise HTTPException(404, "Nenhuma execução pendente para esse thread_id.") from None

    return app
