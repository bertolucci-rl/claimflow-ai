# P4 — Integrações sintéticas e persistência durável

## Estado encontrado

A retomada partiu do commit `a0f4143` (`feat: add policy intelligence and hybrid retrieval`).
Havia uma alteração rastreada em `app/state/repository.py` e 13 arquivos novos no
working tree. Eles já continham contratos MCP, provedor de membros e histórico,
armazenamento de revisões, quarentena documental, serialização, adaptador SQLite
e o esqueleto executável do servidor stdio. A execução dependia de um dataset
ausente, e os componentes ainda careciam de composição e testes da P4.

| Checagem inicial no ambiente virtual | Resultado |
| --- | --- |
| `python -m pytest` | 221 aprovados em 17,28 s, o mesmo total offline da P3 |
| `python -m mypy app` | 4 erros em 2 arquivos, entre 57 arquivos analisados |
| `python -m ruff check .` | Aprovado |
| `python -m ruff format --check .` | 139 arquivos formatados |
| `git diff --check` | Aprovado, com aviso de normalização CRLF |

Os quatro erros do mypy vinham da lista de entradas de histórico sem anotação
e de três atribuições a uma tupla de checagens documentais de tamanho inferido.
O teste com MiniLM registrado na P3 integra a validação final da P4.

## Implementação reaproveitada e concluída

- O servidor stdio e os contratos tipados foram aproveitados. O runtime usa
  negociação de protocolo, um escopo fornecido pelo processo pai, verificação do
  pedido de origem e do snapshot da fonte, além de prazo limitado por chamada.
  Os fixtures executáveis são gerados a partir dos seeds históricos. O provedor
  atende os dez papéis com a mesma lógica de membro e histórico.
- A revisão usa uma intenção durável gravada antes da chamada e uma chave
  determinística por escopo, revisão e motivo. O servidor registra o caso uma vez.
  Repetir a mesma intenção após perda da resposta recupera o protocolo original.
  A publicação do protocolo exige confirmação correlacionada à revisão atual.
- O serviço documental mantém candidatos em quarentena por sessão e deduplica
  conteúdo normalizado. A identificação exige ID sintético e nome canônico.
  A reconciliação reavalia anexos recebidos antes da identificação e exige uma
  seleção explícita quando há mais de um primário plausível. O vínculo de suporte
  valida membro, recibo, evento, data e primário. A remoção do primário desvincula
  os suportes associados e invalida a cadeia de decisão no mesmo commit.
- A promoção verifica a correspondência com o campo da fonte e registra os
  recibos da P2. O cálculo utiliza fatos verificados. A resolução temporal passa
  pelo registro autoritativo da P3, com os mesmos requisitos de completude e
  proveniência, inclusive lacunas por revogação.
- O adaptador SQLite persiste a raiz de estado com JSON versionado, tags
  explícitas e tipos permitidos. A restauração verifica estrutura, digest,
  escopo, emissores, recibos e dependências. O acesso durável usa identificadores
  com escopo para localizar checkpoints e autorizações no repositório confiável.

## Decisões arquiteturais

- SQLite usa WAL, `synchronous=FULL`, `BEGIN IMMEDIATE` e controle de versão
  da raiz. A transação engloba as mutações da P2, inclusive a invalidação de
  autorizações e a reserva de franquia. A serialização em uma raiz favorece
  recuperação simples para o volume sintético. Cada gravação reescreve o snapshot.
- Casos MCP e decisões da aplicação ficam em arquivos SQLite distintos. A
  idempotência reconcilia a fronteira entre as duas transações. A ativação
  deliberada de uma nova fonte de membros e histórico invalida as dependências
  antigas e exige nova obtenção dos dados.
- A entrada documental usa JSON normalizado com marca d’água e origem declarada.
  O extrator determinístico é substituível sob o mesmo contrato de candidatos.
  O cliente MCP e a persistência usam a biblioteca padrão e a dependência
  Pydantic já pinada. O gate existente de 85% inclui agora o código do servidor.

## Validação final

Execução em Windows com CPython 3.12.5 no ambiente virtual do projeto.

| Checagem | Resultado |
| --- | --- |
| Suíte offline com cobertura | 252 aprovados em 68,78 s, incluindo 31 novos casos da P4 |
| Teste separado com MiniLM local | 1 aprovado em 11,24 s |
| `python -m mypy app` | 59 arquivos sem erros |
| `python -m mypy app ingest mcp_server` | 69 arquivos sem erros |
| Ruff lint e formatação | Aprovados, 144 arquivos Python formatados |
| `git diff --check` | Aprovado |
| Experimentos de remoção de guardas da P2 | 5 de 5 detectados |
| Regeneração dos fixtures | Os três arquivos gerados reproduziram os digests anteriores |
| Varredura da árvore pública | 171 arquivos e zero achados nos padrões do scanner |

| Execução | Medida combinada de linhas e branches | Linhas cobertas | Branches cobertos |
| --- | --- | --- | --- |
| Offline | 89,61% | 3.138/3.399 | 822/1.020 |
| Offline e MiniLM | 90,27% | 3.161/3.399 | 828/1.020 |

O gate de 85% passou nas duas execuções. A P3 media 93,03% offline e 94,12% com
MiniLM. A P4 mede também os módulos novos e o servidor MCP, com um denominador
maior. Os 221 testes offline anteriores continuam aprovados. O pytest registrou
um aviso de permissão para escrever o cache em cada execução final. O Git exibiu
avisos sobre arquivos de configuração globais e sobre a normalização CRLF.

Comandos da execução, a partir da raiz e com o ambiente virtual ativo.

```text
python -m pytest --cov --cov-report=term-missing --cov-report=json:.local/p4-coverage-offline.json --basetemp=.local/p4-final-offline -q
python -m pytest evals/retrieval/test_model_runtime.py --cov --cov-append --cov-report=term-missing --cov-report=json:.local/p4-coverage-combined.json --basetemp=.local/p4-final-real -q
python -m mypy app
python -m mypy app ingest mcp_server
python -m ruff check .
python -m ruff format --check .
git diff --check
python -m scripts.check_safety_mutants
python -m scripts.scan_public_tree --output .local/sanitization-p4.json
```

A varredura considera os arquivos rastreados e os novos não ignorados. Ela
cobre padrões de credenciais, caminhos pessoais, artefatos proibidos e
validade de JSON/UTF-8. Nesta rodada, a comparação com fontes privadas ficou
fora do escopo. A implementação usa materiais sintéticos do próprio projeto.

Os testes novos exercitam a fronteira do processo stdio, isolamento por sessão,
membro incompatível e inconclusivo, contaminação por suporte alheio, ambiguidade,
recibo duplicado, promoção atômica, alteração de documentos após autorização,
histórico paginado e respostas malformadas, reabertura idempotente, recuperação
após reinício e encerramento abrupto, concorrência e replay. O cenário de custo
alto e a lacuna normativa geram revisão e deixam a decisão bloqueada.

## Invariantes verificadas

| Invariantes | Evidência da execução |
| --- | --- |
| I-01, I-02, I-09, I-10, I-18 | Escopo local, contratos rejeitando campos indevidos, quarentena, vínculo inequívoco e promoção por fonte |
| I-03 a I-08, I-15, I-19 | Avaliação verificável, Decimal exato, gate explícito, recibos encadeados, rejeição de cópias e invalidação por revisão |
| I-11, I-12 | Continuidade da autoridade temporal e da fronteira de evidência da P3, inclusive lacunas e conhecimento sem escrita |
| I-13, I-14 | Histórico completo, reserva atômica entre conexões e revisão idempotente mesmo após perda de resposta |
| I-16, I-21 | Regressões da projeção imutável e verificação de contexto desatualizado |
| I-17, I-20 | Restauração com versão, corrupção rejeitada, checkpoint obsoleto bloqueado e rollback após erro ou interrupção |

## Limitações e riscos restantes

- O escopo é fornecido pela composição local confiável. A prova de identidade e
  a proveniência são sintéticas. A implantação dependeria de autenticação
  externa, permissões de arquivo e políticas de retenção. O digest detecta
  corrupção acidental dentro desse modelo de confiança.
- O schema inicial aceita sua versão explícita e rejeita formatos desconhecidos.
  Migração automática e restauração de backups antigos exigem trabalho próprio.
  O formato da revisão e o snapshot da aplicação têm ciclos independentes.
- A concorrência foi exercitada com duas conexões SQLite e uma carga pequena.
  O snapshot integral limita a escala. Reservas supersedidas permanecem no
  ledger até uma reconciliação explícita, cujo comando de liberação está fora
  do escopo. Pagamentos reais exigiriam outra autoridade.
- A ingestão lê os documentos JSON gerados. OCR, arquivos binários e a validação
  de autenticidade ficam fora desta execução. A verificação do modelo da P3 é
  local. Os 28 cenários conversacionais continuam sendo um plano de avaliação.
  O servidor implementa as operações locais exercitadas pelo cliente do projeto.
  Cobertura do bootstrap em subprocesso e interoperabilidade com outros clientes
  MCP são limites da validação.

## Arquivos

**Arquivos novos no working tree, incluindo o trabalho retomado**

- `app/documents/lifecycle.py`, `app/documents/service.py`, `app/domain/failures.py`.
- `app/integrations/contracts.py`, `app/integrations/mcp.py`,
  `app/integrations/provider.py`, `app/integrations/reviews.py`,
  `app/integrations/service.py`, `app/runtime/synthetic.py`.
- `app/state/durable.py`, `app/state/serialization.py`, `app/state/sqlite_backend.py`.
- `mcp_server/__init__.py`, `mcp_server/claimflow_mcp/__main__.py`,
  `mcp_server/claimflow_mcp/server.py`, `scripts/build_p4_fixtures.py`.
- `synthetic_data/integrations.json`,
  `synthetic_data/documents/CF-DOC-VEXA-ATTEND.json`,
  `synthetic_data/documents/CF-DOC-VEXA-RECEIPT.json`.
- `tests/integration/test_p4_runtime.py`, `tests/unit/test_p4_serialization.py`
  e `docs/p4_report.md`.

**Arquivos rastreados modificados**

- `app/domain/context.py`, `app/runtime/core.py`, `app/state/repository.py`,
  `app/verification/service.py` e `pyproject.toml`.
- `README.md`, `app/README.md`, `mcp_server/README.md`,
  `synthetic_data/README.md`, `synthetic_data/documents.plan.json` e
  `tests/integration/README.md`.
- `docs/architecture.md`, `docs/evaluation_plan.md`, `docs/mcp_contracts.md`,
  `docs/roadmap.md` e `docs/state_invariants.md`.

## Escopo recomendado para a P5

Após a revisão humana da P4, aprovar separadamente o marco de orquestração
previsto no roadmap. Validar retomada de checkpoints, isolamento de threads,
anexos sem texto e domínio do gate sobre todos os caminhos de decisão. Na P5,
ligar a geração de respostas à projeção autorizada e avaliar as 28 famílias
sintéticas com rubricas congeladas antes do holdout. Manter as medições de
conversa distintas das verificações da P2–P4.
