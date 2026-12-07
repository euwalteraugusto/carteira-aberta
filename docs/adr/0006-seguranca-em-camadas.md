# ADR-0006: Segurança em camadas e limites conhecidos

**Status:** aceito

## Contexto
O agente executa SQL escrito por um modelo de linguagem a partir de texto de usuário. Uma auditoria independente tentou burlar as defesas com cerca de 130 consultas adversariais; esta ADR registra o que ela mudou e o que continua sendo limite.

## Camadas (nenhuma substitui as outras)
1. **Guardrail de entrada:** tamanho máximo, heurística de injeção de prompt e mascaramento de PII. É uma **heurística** (regex com normalização de acentos, caixa e caracteres invisíveis), não uma barreira: foi desenhada para ser contornável por paráfrase, e por isso nada depende dela para segurança.
2. **Guardrail textual de SQL:** palavras proibidas, funções que leem arquivos, rede ou metadados internos (`read_*`, `duckdb_*`, `pragma_*`, `query`, `current_setting`...), identificadores entre aspas tratados como funções, uma instrução só.
3. **Parser do DuckDB:** confirma que há exatamente uma instrução do tipo SELECT. Fechou uma brecha real em que strings `E'...'` com escape por barra fingiam ser uma só instrução.
4. **Banco somente leitura**, sem acesso externo, com `memory_limit`, `threads` limitados e configuração travada (`lock_configuration`), timeout e limite de linhas.
5. **Critic que executa:** o SQL só vira resposta depois de rodar nesse ambiente.
6. **Aprovação humana opcional** para SQL livre.

## Mudanças vindas da auditoria
Parser do DuckDB como camada autoritativa; bloqueio de funções de metadados; limite de memória e configuração travada; mensagens de erro sem caminhos do servidor (para o usuário e para o LLM); falha de LLM, Redis ou rede vira resposta de erro controlada, nunca HTTP 500; `API_KEY` opcional na API; limite de tamanho do `thread_id`; criação do serviço protegida contra concorrência.

## Limites conhecidos (documentados, não resolvidos)
- Não há allowlist de tabelas no SQL livre. O que protege é o conteúdo do banco: só há tabelas de fatos e views de staging cujos arquivos de origem o banco não consegue abrir. A evolução correta é dar ao agente um banco com apenas as tabelas de fatos.
- O timeout não é rígido: algumas funções só checam a interrupção ao terminar. O limite de memória complementa; para garantia real, executar em subprocesso com kill.
- Sem autenticação por padrão e sem rate limit: a API é pensada para localhost. Para expor, usar `API_KEY`, proxy com rate limit e TLS.
- A memória é global e o recall é por palavras. Qualquer dado que um usuário consiga fazer o sistema "aprender" é visível a outros; por isso só metadados estruturados são gravados.
- O dado exfiltrável é o do próprio banco (por exemplo, `customer_id`); o projeto usa dados públicos e anonimizados.
