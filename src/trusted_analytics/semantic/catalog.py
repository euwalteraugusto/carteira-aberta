"""Catálogo de métricas (semantic layer) e geração determinística de SQL."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

DEFAULT_PATH = Path(__file__).with_name("metrics.yml")
_IDENT = re.compile(r"^[a-z_][a-z0-9_]*$")
TIME_DIMENSIONS = ("mes", "ano")
_MONTH = re.compile(r"^(20\d{2})-(0[1-9]|1[0-2])(?:-01)?$")
MAX_FILTER_VALUES = 20


class MetricError(ValueError):
    """Métrica ou dimensão inválida."""


@dataclass(frozen=True)
class Metric:
    name: str
    label: str
    description: str
    table: str
    expression: str
    dimensions: tuple[str, ...]
    sample: str = ""
    min_sample: int = 0


def _literal(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def _condition(dimension: str, value: Any) -> str:
    """Traduz um filtro validado em SQL. Os valores nunca são colados sem tratamento."""
    values = value if isinstance(value, list) else [value]
    if not values or len(values) > MAX_FILTER_VALUES:
        raise MetricError(f"Filtro {dimension!r} precisa de 1 a {MAX_FILTER_VALUES} valores.")
    if any(isinstance(v, bool) or not isinstance(v, (str, int)) or not str(v).strip() for v in values):
        raise MetricError(f"Filtro {dimension!r} aceita apenas textos ou números inteiros.")
    texts = [str(v).strip() for v in values]
    if dimension == "ano":
        if not all(re.fullmatch(r"20\d{2}", t) for t in texts):
            raise MetricError("Filtro 'ano' deve ter 4 dígitos, como 2026.")
        return f"ano in ({', '.join(texts)})"
    if dimension == "mes":
        months = [_MONTH.match(t) for t in texts]
        if not all(months):
            raise MetricError("Filtro 'mes' deve ter o formato AAAA-MM, como 2026-10.")
        dates = ", ".join(f"date '{m[1]}-{m[2]}-01'" for m in months)
        return f"mes in ({dates})"
    if dimension == "ocupacao":  # nomes oficiais variam: busca por trecho, sem acento nem caixa
        parts = [
            f"contains(strip_accents(lower(ocupacao)), strip_accents(lower({_literal(t)})))"
            for t in texts
        ]
        return parts[0] if len(parts) == 1 else f"({' or '.join(parts)})"
    options = ", ".join(f"strip_accents(lower({_literal(t)}))" for t in texts)
    return f"strip_accents(lower({dimension})) in ({options})"


class Catalog:
    def __init__(self, metrics: list[Metric], tables: dict[str, str]):
        self._metrics = {m.name: m for m in metrics}
        self.tables = tables

    @classmethod
    def load(cls, path: Path = DEFAULT_PATH) -> Catalog:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        metrics = [
            Metric(
                name=m["name"],
                label=m["label"],
                description=m["description"],
                table=m["table"],
                expression=m["expression"],
                dimensions=tuple(m.get("dimensions", [])),
                sample=m.get("amostra", ""),
                min_sample=int(m.get("amostra_minima", 0)),
            )
            for m in data["metrics"]
        ]
        tables = {k: v["description"] for k, v in data.get("tables", {}).items()}
        return cls(metrics, tables)

    def list_metrics(self) -> list[Metric]:
        return list(self._metrics.values())

    def get(self, name: str) -> Metric:
        try:
            return self._metrics[name]
        except KeyError:
            raise MetricError(
                f"Métrica desconhecida: {name!r}. Disponíveis: {sorted(self._metrics)}"
            ) from None

    def build_query(
        self,
        name: str,
        dimensions: list[str] | None = None,
        limit: int = 100,
        order: str | None = None,
        filters: dict[str, Any] | None = None,
    ) -> str:
        """Gera o SQL da métrica. Só aceita dimensões e filtros declarados no catálogo.

        Sem `order`, séries por mês saem em ordem cronológica e os demais recortes do maior para o
        menor valor, para que as primeiras linhas sejam o ranking. `order` ("asc"/"desc") força a
        ordenação por valor."""
        metric = self.get(name)
        dims = dimensions or []
        for d in dims:
            if d not in metric.dimensions or not _IDENT.match(d):
                raise MetricError(
                    f"Dimensão {d!r} não permitida para {name!r}. "
                    f"Permitidas: {list(metric.dimensions)}"
                )
        conditions = []
        for d, value in (filters or {}).items():
            if d not in metric.dimensions or not _IDENT.match(d):
                raise MetricError(
                    f"Filtro {d!r} não permitido para {name!r}. Permitidos: {list(metric.dimensions)}"
                )
            conditions.append(_condition(d, value))
        where = f" where {' and '.join(conditions)}" if conditions else ""
        if not isinstance(limit, int) or not 1 <= limit <= 10_000:
            raise MetricError("limit deve ser um inteiro entre 1 e 10000.")

        if order not in (None, "asc", "desc"):
            raise MetricError("order deve ser 'asc' ou 'desc'.")
        select_dims = "".join(f"{d}, " for d in dims)
        group_by = ""
        if dims:
            keys = ", ".join(dims)
            if order is None and any(d in TIME_DIMENSIONS for d in dims):
                order_by = keys
            else:
                order_by = f"{metric.name} {order or 'desc'} nulls last, {keys}"
            having = f" having {metric.sample} >= {metric.min_sample}" if metric.min_sample else ""
            group_by = f" group by {keys}{having} order by {order_by}"
        return (
            f"select {select_dims}{metric.expression} as {metric.name} "
            f"from {metric.table}{where}{group_by} limit {limit}"
        )


def catalog_fingerprint(path: Path = DEFAULT_PATH) -> str:
    """Hash curto do catálogo: muda quando uma fórmula muda (invalida o cache de respostas)."""
    return hashlib.sha1(path.read_bytes()).hexdigest()[:12]
