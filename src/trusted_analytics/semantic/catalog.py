"""Catálogo de métricas (semantic layer) e geração determinística de SQL."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

import yaml

DEFAULT_PATH = Path(__file__).with_name("metrics.yml")
_IDENT = re.compile(r"^[a-z_][a-z0-9_]*$")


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

    def build_query(self, name: str, dimensions: list[str] | None = None, limit: int = 100) -> str:
        """Gera o SQL da métrica. Só aceita dimensões declaradas no catálogo."""
        metric = self.get(name)
        dims = dimensions or []
        for d in dims:
            if d not in metric.dimensions or not _IDENT.match(d):
                raise MetricError(
                    f"Dimensão {d!r} não permitida para {name!r}. "
                    f"Permitidas: {list(metric.dimensions)}"
                )
        if not isinstance(limit, int) or not 1 <= limit <= 10_000:
            raise MetricError("limit deve ser um inteiro entre 1 e 10000.")

        select_dims = "".join(f"{d}, " for d in dims)
        group_by = f" group by {', '.join(dims)} order by {', '.join(dims)}" if dims else ""
        return (
            f"select {select_dims}{metric.expression} as {metric.name} "
            f"from {metric.table}{group_by} limit {limit}"
        )


def catalog_fingerprint(path: Path = DEFAULT_PATH) -> str:
    """Hash curto do catálogo: muda quando uma fórmula muda (invalida o cache de respostas)."""
    return hashlib.sha1(path.read_bytes()).hexdigest()[:12]
