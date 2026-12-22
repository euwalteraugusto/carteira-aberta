"""Critérios de correção: acurácia de execução e checagem de ancoragem (grounding)."""

from __future__ import annotations

import math
import re
from itertools import permutations
from typing import Any

_NUMBER = re.compile(r"\d[\d.,]*")
# Separador de milhar escrito como espaço (comum em modelos): "1 035 964"
_SPACED_THOUSANDS = re.compile(r"(?<=\d)[ \u00a0\u2009\u202f](?=\d{3}(?!\d))")


def _norm_cell(value: Any) -> Any:
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int, float)):
        return round(float(value), 4)
    return str(value) if value is not None else None


def results_match(
    actual: list[list[Any]], expected: list[list[Any]], allow_extra_columns: bool = False
) -> bool:
    """Compara conjuntos de linhas ignorando ordem das linhas e nomes de colunas.

    Com `allow_extra_columns` (opção por caso no golden set), a resposta pode trazer colunas a mais,
    como o valor ao lado do estado pedido."""
    if allow_extra_columns and actual and expected and len(actual[0]) > len(expected[0]):
        return any(
            results_match([[row[i] for i in cols] for row in actual], expected)
            for cols in permutations(range(len(actual[0])), len(expected[0]))
        )
    if len(actual) != len(expected):
        return False
    a = sorted((tuple(_norm_cell(c) for c in row) for row in actual), key=repr)
    e = sorted((tuple(_norm_cell(c) for c in row) for row in expected), key=repr)
    for ra, re_ in zip(a, e, strict=True):
        if len(ra) != len(re_):
            return False
        for ca, ce in zip(ra, re_, strict=True):
            if isinstance(ca, float) and isinstance(ce, float):
                if not math.isclose(ca, ce, rel_tol=1e-6, abs_tol=1e-4):
                    return False
            elif ca != ce:
                return False
    return True


def parse_number(token: str) -> float | None:
    """Interpreta '1.234,56' (pt-BR) e '1234.56' (en) como float."""
    token = token.strip(".,")
    if not token:
        return None
    if "," in token and "." in token:
        # o último separador é o decimal (vale para "1.234,56" e para "1,234.56")
        decimal = "," if token.rfind(",") > token.rfind(".") else "."
        thousands = "." if decimal == "," else ","
        token = token.replace(thousands, "").replace(decimal, ".")
    elif "," in token:
        token = token.replace(",", ".")
    elif token.count(".") > 1 or re.fullmatch(r"\d{1,3}(\.\d{3})+", token):
        token = token.replace(".", "")
    try:
        return float(token)
    except ValueError:
        return None


def _numbers_in(text: str) -> list[float]:
    out = []
    for tok in _NUMBER.findall(_SPACED_THOUSANDS.sub("", text)):
        n = parse_number(tok)
        if n is not None:
            out.append(n)
    return out


def is_grounded(answer: str, question: str, rows: list[list[Any]]) -> bool:
    """Todo número citado na resposta deve vir do resultado, da pergunta ou ser a contagem de linhas.
    É uma checagem barata contra números inventados, não um juiz semântico."""
    allowed = {float(len(rows))}
    allowed.update(_numbers_in(question))
    for row in rows:
        for cell in row:
            if isinstance(cell, (int, float)) and not isinstance(cell, bool):
                allowed.add(float(cell))
            allowed.update(_numbers_in(str(cell)))
    for n in _numbers_in(answer):
        direct = any(math.isclose(n, a, rel_tol=0.01, abs_tol=0.011) for a in allowed)
        # percentuais: 0.1234 pode aparecer como 12,34%
        as_percent = any(math.isclose(n, a * 100, rel_tol=0.01, abs_tol=0.011) for a in allowed)
        if not (direct or as_percent):
            return False
    return True
