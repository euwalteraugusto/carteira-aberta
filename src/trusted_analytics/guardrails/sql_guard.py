"""Guardrail de SQL: aceita apenas uma consulta SELECT/WITH somente leitura.

Camadas, da mais barata à mais forte:
1. Verificações textuais (palavras e funções proibidas, uma instrução só).
2. O parser do próprio DuckDB confirma que há exatamente uma instrução do tipo SELECT.
   Isso fecha brechas que o texto não enxerga, como strings E'...' com escape por barra.
3. (fora deste módulo) O banco abre em modo somente leitura, sem acesso externo.

Nenhuma camada substitui as outras.
"""

from __future__ import annotations

import re

import duckdb

MAX_SQL_LENGTH = 8_000

_FORBIDDEN_WORDS = re.compile(
    r"\b(insert|update|delete|drop|alter|create|truncate|attach|detach|copy|pragma|install|"
    r"load|export|import|call|set|reset|vacuum|checkpoint|merge|grant|revoke|execute)\b",
    re.IGNORECASE,
)

# Funções que leem arquivos, rede, metadados internos ou executam SQL dinâmico.
_FORBIDDEN_FUNCTIONS = re.compile(
    r"\b(read_\w+|\w+_scan|sniff_csv|glob|http_get|duckdb_\w+|pragma_\w+|pg_\w+|"
    r"(?:export|import|load|install|attach|detach)_\w+|current_setting|getenv|query|query_table)\s*\(",
    re.IGNORECASE,
)
_FORBIDDEN_SCHEMAS = re.compile(r"\b(information_schema|pg_catalog)\b", re.IGNORECASE)


class SqlGuardError(ValueError):
    """SQL rejeitado pelo guardrail."""


def _strip_literals_and_comments(sql: str) -> str:
    """Remove comentários e esvazia strings. Identificadores entre aspas duplas são mantidos
    sem as aspas, para que `"read_csv"('x')` seja visto como `read_csv('x')`."""
    out: list[str] = []
    i, n = 0, len(sql)
    while i < n:
        ch = sql[i]
        nxt = sql[i + 1] if i + 1 < n else ""
        if ch == "-" and nxt == "-":
            while i < n and sql[i] != "\n":
                i += 1
        elif ch == "/" and nxt == "*":
            end = sql.find("*/", i + 2)
            if end == -1:
                raise SqlGuardError("Comentário de bloco não fechado.")
            i = end + 2
            out.append(" ")
        elif ch in ("'", '"'):
            quote = ch
            i += 1
            chars: list[str] = []
            while i < n:
                if sql[i] == quote:
                    if i + 1 < n and sql[i + 1] == quote:  # aspas escapadas
                        chars.append(quote)
                        i += 2
                        continue
                    break
                chars.append(sql[i])
                i += 1
            else:
                raise SqlGuardError("Literal entre aspas não fechado.")
            i += 1
            out.append("''" if quote == "'" else "".join(chars))
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def _require_single_select(sql: str) -> None:
    try:
        statements = duckdb.extract_statements(sql)
    except duckdb.Error:
        raise SqlGuardError("SQL inválido: o parser do banco não conseguiu interpretá-lo.") from None
    if len(statements) != 1:
        raise SqlGuardError("Apenas uma instrução SQL por vez.")
    if statements[0].type != duckdb.StatementType.SELECT:
        raise SqlGuardError("Apenas consultas SELECT/WITH são permitidas.")


def validate_readonly_sql(sql: str) -> str:
    """Valida e devolve o SQL limpo (sem ';' final). Lança SqlGuardError se inválido."""
    if not sql or not sql.strip():
        raise SqlGuardError("SQL vazio.")
    if len(sql) > MAX_SQL_LENGTH:
        raise SqlGuardError(f"SQL maior que {MAX_SQL_LENGTH} caracteres.")

    code = _strip_literals_and_comments(sql).strip().rstrip(";").strip()
    if not code:
        raise SqlGuardError("SQL vazio após remover comentários.")
    if ";" in code:
        raise SqlGuardError("Apenas uma instrução SQL por vez.")
    if not re.match(r"^(select|with)\b", code, re.IGNORECASE):
        raise SqlGuardError("Apenas consultas SELECT/WITH são permitidas.")
    word = _FORBIDDEN_WORDS.search(code)
    if word:
        raise SqlGuardError(f"Palavra-chave não permitida: {word.group(1).lower()}.")
    func = _FORBIDDEN_FUNCTIONS.search(code)
    if func:
        raise SqlGuardError(f"Função não permitida: {func.group(1).lower()}.")
    if _FORBIDDEN_SCHEMAS.search(code):
        raise SqlGuardError("Acesso a catálogos internos não é permitido.")

    clean = sql.strip().rstrip(";").strip()
    _require_single_select(clean)
    return clean
