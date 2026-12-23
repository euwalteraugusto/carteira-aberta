"""Configuração lida de variáveis de ambiente (ver .env.example)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

# Carrega o .env da raiz (chaves e opções locais). Variáveis já definidas no ambiente têm
# prioridade. TA_SKIP_DOTENV=1 desliga o carregamento (usado nos testes, para não dependerem
# da configuração de quem os roda).
if not os.environ.get("TA_SKIP_DOTENV"):
    from dotenv import load_dotenv

    load_dotenv(REPO_ROOT / ".env", override=False, encoding="utf-8-sig")


@dataclass(frozen=True)
class Settings:
    warehouse_path: Path
    sql_max_rows: int
    sql_timeout_s: float = 15.0
    sql_memory_limit: str = "1GB"

    @classmethod
    def from_env(cls) -> Settings:
        raw = Path(os.environ.get("WAREHOUSE_PATH", "data/warehouse/agent.duckdb"))
        path = raw if raw.is_absolute() else REPO_ROOT / raw
        return cls(
            warehouse_path=path,
            sql_max_rows=int(os.environ.get("SQL_MAX_ROWS", "500")),
            sql_timeout_s=float(os.environ.get("SQL_TIMEOUT_SECONDS", "15")),
            sql_memory_limit=os.environ.get("SQL_MEMORY_LIMIT", "1GB"),
        )
