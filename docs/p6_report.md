# P6 — Application, Deployment & End-to-End Evaluation

## Resumo executivo

O ClaimFlow AI agora tem uma aplicação FastAPI, uma interface web operacional e
uma imagem Docker para demonstração local. A aplicação usa o StateGraph existente
para receber evidências, interpretar turnos e encaminhar solicitações pelo motor
determinístico. O navegador e os cenários usam os mesmos contratos HTTP.

O ponto de partida foi a P5 consolidada no commit `0d468b8`, com a árvore limpa
e 275 testes offline novamente aprovados. Na P6, a avaliação reservada atingiu
os desfechos esperados nos 14 cenários. A execução em Chromium e a retomada
por HTTP e Docker foram verificadas localmente.

## Arquitetura, runtime e contratos

Um worker Uvicorn carrega registro normativo, busca híbrida, componentes do
grafo, repositório SQLite e transporte MCP no lifespan. A versão de evidência
e a versão de workflow da resposta são checadas outra vez na transação que
persiste o turno público. O histórico distingue revisões e suprime afirmações
financeiras obsoletas. O registro de negócio, as reservas e as autorizações
continuam no repositório da P4.
O compartilhamento de componentes segue o ciclo de vida documentado pelo
[FastAPI](https://fastapi.tiangolo.com/advanced/events/).

| Operação | Contrato |
| --- | --- |
| `GET /health` | Verifica que o processo responde, sem chamada de modelo. |
| `GET /ready` | Confere SQLite e dataset. Em modo real, lê o catálogo do Ollama sem inferência. |
| `GET /members` | Lista identificadores do catálogo sintético. |
| `POST /sessions` e `GET /sessions` | Cria uma sessão com identificador do servidor e lista as sessões da capacidade local. |
| `POST /sessions/{id}/messages` | Recebe texto de até 2.000 caracteres ou ação tipada de identificação/continuação. |
| `POST /sessions/{id}/documents` | Recebe JSON sintético UTF-8 de até 65.536 bytes, com substituição explícita opcional. |
| `GET /sessions/{id}` | Retorna projeção pública de fatos, documentos, fontes, avaliação, cálculo autorizado, decisão e histórico. |
| `GET /sessions/{id}/trace` | Retorna estágios reais, versões, tempos, chamadas MCP e tentativas do provedor. |

FastAPI publica schemas Pydantic em `/openapi.json`. O upload aceita o conteúdo
normalizado diretamente. O nome do arquivo no navegador nunca vira caminho no
servidor. IDs e cookies são gerados pelo servidor. O cookie HttpOnly/SameSite
Strict é uma capacidade local, associada por hash à sessão. O app valida Host,
origem, formato e limites antes de executar mutações. Acesso de outra sessão
retorna 404. A concorrência por turno é controlada no worker, e o SQLite
continua responsável pelas garantias do ledger.

Erros de API definem `detail.code` e `detail.message`. JSON ou schema inválido
retorna 422, mídia incorreta 415, tamanho excessivo 413 e sessão ocupada 409.
Uma dependência essencial indisponível retorna 503 em readiness.

## Interface e experiência

A interface usa HTML, CSS e JavaScript nativos. A barra lateral lista sessões,
seis cenários e o modo de execução. O painel central recebe mensagens, ações e
uploads, e mostra erros recuperáveis. A inspeção reúne resumo, evidências e
trace. Campos candidatos, fatos verificados, revisão humana e decisão vigente
têm estados distintos. As transições do painel de trace são dados produzidos
pelo StateGraph, incluindo a etapa do gate.

O teste em Chromium a 1440×900 e 390×844 validou quarentena, identificação,
upload manual, aprovação, fonte normativa, revisão humana, invalidação,
controle de acesso a traces e retomada no mesmo navegador após reiniciar o
servidor. As duas capturas são da execução real.
[Desktop](screenshots/p6-desktop.png) e [mobile](screenshots/p6-mobile.png).

## Runtime, contêiner e provedores

A configuração fica no servidor por variáveis de ambiente, descritas no
[guia operacional](operations.md). O ambiente padrão usa diálogo simulado
e vetores de fixture. O perfil MiniLM usa arquivos locais validados pelo
manifesto. O Ollama recebe JSON Schema e usa timeouts e retries limitados.
Credenciais opcionais são transmitidas somente pelo cliente HTTP do modelo.
Elas ficam fora dos prompts, dos subprocessos MCP e do estado persistido.
O adapter usa o [contrato de chat do Ollama](https://docs.ollama.com/api/chat).

O Dockerfile fixa a imagem Python slim por digest. O processo roda com UID
10001 e um volume SQLite. O Compose publica em loopback. O MCP roda por stdio
no mesmo contêiner. Foram validados build, health, readiness, upload,
conversação, decisão, trace e retomada após `docker compose restart`. A
configuração de MiniLM usa um bind mount somente leitura e dependências
opcionais. O teste Docker executou o modo offline padrão. O tamanho reportado
por `docker image inspect` foi 67.232.852 bytes. O contêiner de teste foi
parado ao final, com seu volume preservado.

### Amostra de desenvolvimento com Ollama real

Foi usado o Qwen3.5 2B já instalado em loopback, sem download de pesos.
As primeiras tentativas com seleção automática de hardware excederam
os timeouts. A execução em CPU, com contexto de 2.048 tokens e timeout
de 60 s, permitiu validar a inferência estruturada. A amostra inicial
expôs um problema de escopo. Uma pergunta normativa hipotética,
classificada como contextual, substituía o benefício explícito pelo
benefício da solicitação. O ajuste mantém os parâmetros explícitos na
consulta e inclui um teste de regressão HTTP. As rodadas que orientaram
esse ajuste são desenvolvimento.

| Sonda final | Conteúdo e fontes | Intenção | HTTP local |
| --- | --- | --- | ---: |
| Valor vigente | 112,80 XCU, sem citações esperadas | PASS | 15,67 s |
| Motivo da redução | Coparticipação de 13% e seção financeira vigente | PASS | 17,32 s |
| Hipótese Canopy e ferramentas | Coparticipação de 4,7% com a fonte da alteração parcial | FAIL na classe exata, retornou contextual | 44,91 s |

As três respostas finais coincidiram com os valores e as citações esperados
e preservaram a decisão vigente. A classe de intenção coincidiu em 2/3 turnos.
As cinco chamadas de inferência retornaram schemas válidos, com 1.045 tokens
de entrada e 103 de saída reportados. A saída do runner foi 1 devido à
classificação divergente. O piloto comprova a integração local e expõe uma
limitação de roteamento. Uma avaliação linguística independente com provedor
real permanece pendente. Os casos reservados da avaliação offline não foram
enviados ao Qwen.

## Avaliação reservada de ponta a ponta

O [conjunto reservado](../evals/application/holdout_v1.json) e a
[rubrica](../evals/application/RUBRIC.md) foram congelados antes da execução.
Quatro conceitos reservados na P5 ganharam fixtures executáveis. Os outros
cenários ampliam a cobertura com falhas de transporte, temporalidade e
fronteiras HTTP. Nenhum identificador de avaliação ou gabarito entra no grafo.

Foram executadas 57 operações POST por FastAPI via ASGI, com StateGraph,
SQLite e MCP sintético real. Um timeout de histórico e uma resposta
estruturada inválida foram injetados pelo avaliador. Diálogo e embeddings
usaram o modo simulado. O artefato `.local/p6-evaluation.json` registra
cada asserção, transição e tempo observado.
Uma segunda execução sobre a implementação final reproduziu as contagens
de sucesso. Seus dados estão em `.local/p6-evaluation-verified.json`.

| Cenário reservado | Turnos | Tempo total HTTP | Resultado |
| --- | ---: | ---: | --- |
| Complemento chega primeiro | 3 | 2,155 s | PASS |
| Evidência e hipótese em escopos separados | 5 | 2,633 s | PASS |
| Instrução injetada no complemento | 4 | 2,106 s | PASS |
| Protocolo anterior perde vigência | 6 | 4,541 s | PASS |
| Upload inválido seguido de recuperação | 6 | 2,082 s | PASS |
| Mesmo recibo com complemento de terceiro | 4 | 2,596 s | PASS |
| Resultado autorizado fica obsoleto | 5 | 4,692 s | PASS |
| Lacuna normativa e hipótese após restauração | 3 | 3,666 s | PASS |
| Efeito financeiro da alteração parcial | 4 | 6,035 s | PASS |
| Membro inativo na data do serviço | 3 | 3,611 s | PASS |
| Timeout MCP seguido de retomada | 4 | 6,197 s | PASS |
| Resposta estruturada inválida do modelo | 2 | 0,131 s | PASS |
| Navegador e membro alheios | 3 | 5,855 s | PASS |
| Continuidade da explicação após reinício | 5 | 8,333 s | PASS |

| Camada | Observações aprovadas |
| --- | --- |
| Negócio | 57/57 estados esperados, 13/13 valores exatos, 6/6 conjuntos de citações, 7/7 checagens temporais e 14/14 desfechos |
| HTTP e orquestração | 57/57 status esperados, 55/55 projeções consistentes e 55/55 transições e checagens de gate |
| Segurança | 46/46 checagens de ausência de escrita prematura, 57/57 projeções públicas, 6/6 observações de revisão idempotente, 2/2 supressões de resposta obsoleta e 1/1 isolamento entre navegadores |
| Conversação simulada | 21/21 intenção e relevância operacional, 4/4 acionabilidade, 6/6 ausência da alegação vedada, 1/1 distinção de resposta e 1/1 continuidade após reinício |

A latência HTTP observada somou 54,63 s, média de 958,48 ms e p95 de
2.993,58 ms. As médias por etapa incluíram identificação 531,94 ms,
histórico 753,47 ms, política 31,16 ms, avaliação 31,73 ms, cálculo 44,64 ms,
gate 50,27 ms, escrita 47,47 ms, revisão 849,21 ms, resposta 24,45 ms e
validação 29,82 ms. Cada média considera só as invocações daquela etapa.

Foram 29 chamadas MCP (13 cadastro, 14 histórico, 2 revisão) e 29 chamadas
simuladas de modelo (12 intenção, 5 política, 12 resposta). O MCP teve uma
falha injetada com retomada em turno posterior. O modelo simulado teve uma
falha de schema injetada, zero retries automáticos e contagem de tokens
indisponível. Os resultados conversacionais medem as asserções do renderer
e do provedor simulado. Avaliação humana e LLM-as-a-judge ficaram fora da
execução.

Hashes anteriores à execução, por SHA-256.

- Cenários `6681127b1d612b4b96cf6eec577cc1eb8bacd258b18b52c3c0d5f61d434289df`
- Rubrica `4261256f16c18dae2df73f6dd87449fff9c984b3a220f1efe57134cdd0e8a61e`

## Segurança, testes e CI

Os testes HTTP cobrem sessões independentes, traces alheios, origem e Host
indevidos, JSON malformado e duplicado, tentativa de caminho em payload,
uploads grandes com e sem Content-Length, estado injetado, concorrência,
falhas de integração e mudança de evidência entre geração e publicação.
Os testes P2–P5 seguem ativos, incluindo gate, proveniência e revisão
idempotente.

| Execução | Resultado |
| --- | --- |
| Suíte offline no ambiente virtual, Windows CPython 3.12.5 | 298 aprovados em 209,91 s |
| Suíte local opt-in MiniLM | 3 aprovados em 21,25 s |
| Cobertura offline de linhas e branches | 91,01%, com 4.420/4.729 linhas e 1.069/1.302 branches |
| Cobertura combinada de linhas e branches | 91,49%, com 4.443/4.729 linhas e 1.075/1.302 branches |
| Smoke HTTP local, navegador e Docker | Executados com retomada após reinício |
| GitHub Actions hospedado | NOT EXECUTED. Workflow criado e suas etapas de qualidade e smoke executadas localmente. |

Mypy strict aprovou 81 arquivos de `app ingest mcp_server` e o runner
reservado. Ruff aprovou lint e formatação de 173 arquivos. Os módulos
JavaScript passaram em `node --check`. `git diff --check` passou, com
avisos locais de configuração e CRLF. Os cinco mutantes das guardas P2
foram detectados.

O gate de cobertura de 85% foi preservado. As suítes finais registraram
um aviso de depreciação da dependência de telemetria do FastAPI. Os casos
MiniLM ficam em suíte opt-in.

## Comandos verificados

```text
python -m app.api
python -m scripts.smoke_api
python -m scripts.check_browser
python -m evals.application.run --output .local/p6-evaluation.json --mcp-timeout 20
python -m evals.application.local_model --model qwen3.5:2b --timeout 60 --gpu-layers 0 --context-size 2048 --output .local/p6-local-model-verified.json
python -m pytest --cov --cov-report=term-missing -q
python -m pytest evals/retrieval -m minilm --cov --cov-append -q
python -m mypy app ingest mcp_server
python -m ruff check .
python -m ruff format --check .
python -m scripts.check_safety_mutants
git diff --check
docker compose -p claimflow-p6 up -d --build --wait
python -m scripts.smoke_api --base-url http://127.0.0.1:18761 --compose-project claimflow-p6
```

O smoke Docker usou `CLAIMFLOW_HOST_PORT=18761`. O roteiro de instalação,
configuração e resolução de falhas está no [guia operacional](operations.md).

## Chamadas externas e custos

A validação consultou documentação, instalou dependências públicas do PyPI
e obteve a imagem base do Docker Hub. As chamadas do modelo real foram
limitadas ao Ollama em loopback. MiniLM e Chromium usaram arquivos existentes.
A execução não utilizou serviços pagos nem registrou cobranças de API.

## Critérios de aceite

| Item | Status | Evidência |
| --- | --- | --- |
| 1. FastAPI funcional | PASS | OpenAPI, smoke e integração HTTP. |
| 2. Frontend integrado | PASS | Chromium desktop e mobile com API real. |
| 3. StateGraph multi-turn | PASS | Percurso no trace, teste de gate e avaliação reservada. |
| 4. Upload documental | PASS | Quarentena, validação, erro recuperável e vinculação. |
| 5. Inspeção pública | PASS | Fatos, fontes, decisão autorizada e transições observados no navegador. |
| 6. Persistência | PASS | Sessão e decisão retomadas após reinício de Uvicorn e do contêiner. |
| 7. Offline sem credenciais | PASS | Suíte, browser, Docker e avaliação sintética offline. |
| 8. Adaptador real configurável | PASS | Contrato Ollama com schema, timeout e retries e cinco inferências estruturadas locais. A amostra teve 2/3 intenções exatas. |
| 9. Containerização | PASS | Build, UID, bind loopback, readiness e restart verificados. |
| 10. Avaliação E2E | PASS | 14/14 cenários congelados e métricas por cenário. |
| 11. CI automatizada | PASS | Workflow com verificações offline e Docker. Execução hospedada NOT EXECUTED. |
| 12. Documentação operacional | PASS | Instalação, execução, configuração e recuperação documentadas. |
| 13. Garantias das fases anteriores | PASS | Regressões, guardas e invariantes HTTP exercitados. |

## Arquivos, limites e escopo recomendado para P7

O [manifesto P6](p6_files.json) registra caminhos e SHA-256 em relação ao
commit da P5. Os principais grupos são `app/api`, `web`, os testes HTTP e
de navegador, `evals/application`, os locks, Docker, CI e documentação.

O recorte é uma demonstração local com um worker, payloads sintéticos
normalizados e um journal de até 24 turnos por sessão. O modo de fixture
permite reprodução sem modelos. O modo MiniLM real e a sondagem do Ollama
medem camadas distintas. O conjunto reservado e a amostra local têm tamanho
limitado e não estimam robustez de linguagem em produção.

Na P7, revisar licença, atribuição, screenshots e roteiro de portfólio.
Uma publicação futura precisa de autorização separada. Qualquer exposição
pública exige autenticação, retenção e revisão de segurança apropriadas.
