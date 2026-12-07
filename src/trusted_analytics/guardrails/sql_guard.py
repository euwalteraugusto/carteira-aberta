"""Guardrail de SQL: aceita apenas uma consulta SELECT/WITH somente leitura.

Esta é a PRIMEIRA camada de defesa. A segunda é abrir o DuckDB em modo read-only com
acesso externo desabilitado (ver mcp_server/warehouse.py). Nenhuma das duas substitui a outra.
"""

from __future__ import annotations

import re

MAX_SQL_LENGTH = 8_000

_FORBIDDEN = re.compile(
    r"\b(insert|update|delete|drop|alter|create|truncate|attach|detach|copy|pragma|install|"
    r"load|export|import|call|set|reset|vacuum|checkpoint|merge|grant|revoke|execute|"
    r"read_csv|read_csv_auto|read_parquet|read_json|read_json_auto|read_text|read_blob|"
    r"parquet_scan|sniff_csv|glob|http_get)\b",
    re.IGNORECASE,
)


class SqlGuardError(ValueError):
    """SQL rejeitado pelo guardrail."""


def _strip_literals_and_comments(sql: str) -> str:
    """Remove comentários e substitui literais/identificadores entre aspas por vazio,
    para que palavras proibidas dentro de strings não gerem falso positivo."""
    out: list[str] = []
    i, n = 0, len(sql)
    while i < n:
        ch = sql[i]
        nxt = sql[i + 1] if i + 1 < n else ""
        if ch == "-" and nxt == "-":  # comentário de linha
            while i < n and sql[i] != "\n":
                i += 1
        elif ch == "/" and nxt == "*":  # comentário de bloco
            end = sql.find("*/", i + 2)
            if end == -1:
                raise SqlGuardError("Comentário de bloco não fechado.")
            i = end + 2
            out.append(" ")
        elif ch in ("'", '"'):  # literal ou identificador entre aspas
            quote = ch
            i += 1
            while i < n:
                if sql[i] == quote:
                    if i + 1 < n and sql[i + 1] == quote:  # aspas escapadas
                        i += 2
                        continue
                    break
                i += 1
            else:
                raise SqlGuardError("Literal entre aspas não fechado.")
            i += 1
            out.append(quote * 2)
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def validate_readonly_sql(sql: str) -> str:
    """Valida e devolve o SQL limpo (sem ';' final). Lança SqlGuardError se inválido."""
    if not sql or not sql.strip():
        raise SqlGuardError("SQL vazio.")
    if len(sql) > MAX_SQL_LENGTH:
        raise SqlGuardError(f"SQL maior que {MAX_SQL_LENGTH} caracteres.")

    code = _strip_literals_and_comments(sql).strip()
    code = code.rstrip(";").strip()
    if not code:
        raise SqlGuardError("SQL vazio após remover comentários.")
    if ";" in code:
        raise SqlGuardError("Apenas uma instrução SQL por vez.")
    if not re.match(r"^(select|with)\b", code, re.IGNORECASE):
        raise SqlGuardError("Apenas consultas SELECT/WITH são permitidas.")
    found = _FORBIDDEN.search(code)
    if found:
        raise SqlGuardError(f"Palavra-chave não permitida: {found.group(1).lower()}.")
    return sql.strip().rstrip(";").strip()
