"""No CI, teste pulado conta como falha.

Os testes de integração se pulam sozinhos quando faltam dependências ou o warehouse. Isso é
conveniente localmente, mas no CI esconderia um import quebrado atrás de um "verde".
"""

import os

import pytest

# Antes de qualquer import do projeto: os testes não leem o .env de quem os roda.
os.environ["TA_SKIP_DOTENV"] = "1"


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if report.skipped and os.environ.get("CI"):
        report.outcome = "failed"
        report.longrepr = "Teste pulado no CI: dependência ou warehouse ausente. Corrija o ambiente."
