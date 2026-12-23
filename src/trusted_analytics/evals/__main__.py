"""CLI do harness.

Offline (sem API):   python -m trusted_analytics.evals --provider scripted
Regressão simulada:  python -m trusted_analytics.evals --provider scripted --degraded
Modelo real:         python -m trusted_analytics.evals --provider openai_compat --pause 3
                     (ou ollama, anthropic; ver README para provedores gratuitos)

Sai com código 1 se a acurácia ficar abaixo de --min-accuracy (gate de CI).
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

from ..config import REPO_ROOT
from .oracle import build_oracle_llm
from .runner import load_golden, run_eval


def _markdown(report: dict, title: str) -> str:
    s = report["summary"]
    lines = [f"# {title}", "", "| Métrica | Valor |", "|---|---|"]
    lines += [f"| {k} | {v} |" for k, v in s.items()]
    lines += ["", "| Caso | Tipo | Passou | Status | Motivo |", "|---|---|---|---|---|"]
    lines += [
        f"| {c['id']} | {c['kind']} | {'sim' if c['passed'] else 'NÃO'} | {c['status']} | {c['reason']} |"
        for c in report["cases"]
    ]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="trusted_analytics.evals")
    ap.add_argument("--provider", default="scripted", help="scripted | openai_compat | ollama | anthropic")
    ap.add_argument("--degraded", action="store_true", help="(scripted) simula uma regressão")
    ap.add_argument("--min-accuracy", type=float, default=0.95)
    ap.add_argument("--pause", type=float, default=0.0,
                    help="segundos entre casos (planos gratuitos têm limite de requisições)")
    ap.add_argument("--out", default=str(REPO_ROOT / "evals" / "reports"))
    ap.add_argument("--only", default="", help="ids separados por vírgula (poupa cota)")
    args = ap.parse_args(argv)

    cases = load_golden()
    only = {i for i in args.only.split(",") if i}
    if only:
        unknown = only - {c["id"] for c in cases}
        if unknown:
            ap.error(f"ids desconhecidos: {sorted(unknown)}")
    if args.provider == "scripted":
        llm = build_oracle_llm(cases, degraded=args.degraded)
    else:
        from ..agents.llm import get_llm

        llm = get_llm(args.provider)
    if only:
        cases = [c for c in cases if c["id"] in only]

    report = run_eval(llm, cases, pause_s=args.pause)
    label = args.provider + ("-degraded" if args.degraded else "")
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    (out_dir / f"{label}-{stamp}.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (out_dir / f"{label}-latest.md").write_text(_markdown(report, f"Eval: {label}"), encoding="utf-8")

    summary = report["summary"]
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    failed = [c["id"] for c in report["cases"] if not c["passed"]]
    if failed:
        print(f"Casos reprovados: {failed}", file=sys.stderr)
    if summary.get("aborted"):
        print(f"INCOMPLETO: {summary['aborted']}", file=sys.stderr)
        return 2
    if summary["accuracy"] < args.min_accuracy:
        print(f"FALHA: acurácia {summary['accuracy']} < {args.min_accuracy}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
