"""Baixa os microdados do Novo CAGED (Ministério do Trabalho e Emprego) e grava em Parquet.

Fonte oficial, pública e gratuita: ftp://ftp.mtps.gov.br/pdet/microdados/NOVO CAGED/
Cada mês tem três arquivos .7z:
  MOV  movimentações declaradas no prazo
  FOR  movimentações declaradas fora do prazo (referem-se a meses anteriores)
  EXC  exclusões (devem ser subtraídas)

O número ajustado de um mês é MOV + FOR - EXC, agrupado pelo mês da movimentação. Por isso a
origem é guardada na coluna `arquivo`; a regra é aplicada no dbt.

Uso:  python scripts/download_caged.py [--inicio 202201] [--fim 202610] [--paralelo 3]

Pode ser interrompido: meses prontos são pulados e downloads parciais continuam de onde pararam.
O servidor é lento; o histórico completo soma cerca de 3 GB e leva horas. Nada é versionado.
"""

from __future__ import annotations

import argparse
import ftplib
import shutil
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

HOST = "ftp.mtps.gov.br"
BASE = "/pdet/microdados/NOVO CAGED"
OUT = Path(__file__).resolve().parents[1] / "data" / "raw" / "caged"
KINDS = ("MOV", "FOR", "EXC")
_convert_lock = threading.Lock()  # um mês descompactado ocupa cerca de 450 MB

# nome no arquivo oficial -> (nome no Parquet, tipo)
COLUMNS = {
    "competênciamov": ("competencia", "integer"),
    "uf": ("uf", "utinyint"),
    "município": ("municipio", "integer"),
    "seção": ("secao", "varchar"),
    "saldomovimentação": ("saldo", "tinyint"),
    "cbo2002ocupação": ("cbo", "varchar"),
    "categoria": ("categoria", "usmallint"),
    "graudeinstrução": ("instrucao", "utinyint"),
    "idade": ("idade", "usmallint"),
    "horascontratuais": ("horas", "double"),
    "raçacor": ("raca_cor", "utinyint"),
    "sexo": ("sexo", "utinyint"),
    "tipomovimentação": ("tipo_movimentacao", "utinyint"),
    "indtrabintermitente": ("intermitente", "utinyint"),
    "indicadoraprendiz": ("aprendiz", "utinyint"),
    "salário": ("salario", "double"),
    "unidadesaláriocódigo": ("unidade_salario", "utinyint"),
}


def months(start: int, end: int) -> list[int]:
    out, year, month = [], start // 100, start % 100
    while year * 100 + month <= end:
        out.append(year * 100 + month)
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return out


def fetch(remote: str, target: Path, attempts: int = 8) -> None:
    """Baixa com retomada: o servidor derruba conexões longas com frequência."""
    for attempt in range(1, attempts + 1):
        try:
            with ftplib.FTP(HOST, timeout=60) as ftp:
                ftp.login()
                ftp.voidcmd("TYPE I")
                size = ftp.size(remote)
                done = target.stat().st_size if target.exists() else 0
                if size is not None and done > size:
                    target.unlink()
                    done = 0
                if done != size:
                    with target.open("ab") as fh:
                        ftp.retrbinary(f"RETR {remote}", fh.write, rest=done or None)
                if size is None or target.stat().st_size == size:
                    return
        except (OSError, EOFError, ftplib.Error) as exc:
            # 550 costuma ser arquivo inexistente (repetir não resolve), mas este servidor também
            # o usa para um timeout interno: "550 The semaphore timeout period has expired".
            if isinstance(exc, ftplib.error_perm) and "timeout" not in str(exc).lower():
                raise
            print(f"  {target.name}: tentativa {attempt} falhou ({exc})", file=sys.stderr)
            time.sleep(min(60, 5 * attempt))
    raise RuntimeError(f"não foi possível baixar {remote}")


def select_sql(kind: str) -> str:
    cols = []
    for source, (name, kind_sql) in COLUMNS.items():
        value = f'"{source}"'
        if kind_sql == "double":
            value = f"replace({value}, ',', '.')"
        cols.append(f"try_cast({value} as {kind_sql}) as {name}")
    return ", ".join([*cols, f"'{kind}' as arquivo"])


def convert(archives: dict[str, Path], target: Path, work: Path) -> int:
    import duckdb
    import py7zr

    parts = []
    for kind, archive in archives.items():
        folder = work / kind
        shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir(parents=True)
        with py7zr.SevenZipFile(archive) as z:
            names = z.getnames()
            if len(names) != 1 or Path(names[0]).name != names[0]:
                raise RuntimeError(f"conteúdo inesperado em {archive.name}: {names}")
            z.extractall(folder)
        source = (folder / names[0]).as_posix().replace("'", "''")
        parts.append(
            f"select {select_sql(kind)} from "
            f"read_csv('{source}', delim=';', header=true, all_varchar=true)"
        )
    tmp = target.with_suffix(".tmp")
    con = duckdb.connect()
    try:
        con.execute("set memory_limit='2GB'; set threads=2; set preserve_insertion_order=false")
        con.execute(
            f"copy ({' union all '.join(parts)}) to '{tmp.as_posix()}' (format parquet, compression zstd)"
        )
        rows, bad = con.execute(
            "select count(*), count(*) filter (where competencia is null or saldo is null) "
            f"from read_parquet('{tmp.as_posix()}')"
        ).fetchone()
    finally:
        con.close()
    if not rows or bad:
        tmp.unlink(missing_ok=True)
        raise RuntimeError(f"{target.name}: {rows} linhas, {bad} sem mês ou saldo")
    tmp.replace(target)
    return rows


def process(month: int) -> str:
    target = OUT / f"caged_{month}.parquet"
    if target.exists():
        return f"{month}: já pronto"
    work = OUT / "parcial" / str(month)
    work.mkdir(parents=True, exist_ok=True)
    archives = {}
    for kind in KINDS:
        name = f"CAGED{kind}{month}.7z"
        archives[kind] = work / name
        fetch(f"{BASE}/{month // 100}/{month}/{name}", archives[kind])
    with _convert_lock:
        rows = convert(archives, target, work)
    shutil.rmtree(work)  # criada por este script; o Parquet já foi validado
    return f"{month}: {rows:,} linhas"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--inicio", type=int, default=202201)
    ap.add_argument("--fim", type=int, default=202610)
    ap.add_argument("--paralelo", type=int, default=3, choices=range(1, 5))
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)

    # Outubros primeiro: permitem comparar anos antes de o histórico inteiro chegar.
    todo = sorted(months(args.inicio, args.fim), key=lambda m: (m % 100 != 10, -m))
    failed = []
    with ThreadPoolExecutor(args.paralelo) as pool:
        jobs = {pool.submit(process, m): m for m in todo}
        for job in as_completed(jobs):
            try:
                print(job.result(), flush=True)
            except Exception as exc:  # noqa: BLE001  um mês com problema não derruba os demais
                failed.append(jobs[job])
                print(f"{jobs[job]}: FALHOU ({exc})", file=sys.stderr, flush=True)
    if failed:
        print(f"Meses com falha: {sorted(failed)}. Rode de novo para tentar só eles.", file=sys.stderr)
        return 1
    print("OK.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
