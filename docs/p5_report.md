# P5 — Agentic Orchestration & Conversational Intelligence

## 1. Resumo executivo

O ClaimFlow AI agora executa conversas de múltiplos turnos no terminal. Um
`StateGraph` do LangGraph conecta a interpretação a serviços determinísticos
para documentos, normas, avaliação financeira e decisão. O modo offline usa
fixtures sintéticos, um provedor simulado, SQLite e o servidor MCP local.

Na retomada, a P4 estava consolidada no commit `19830d7`, com a árvore limpa.
A reexecução inicial confirmou 252 testes offline aprovados. O commit anterior
inclui um arquivo na raiz contendo oito avisos de normalização do Git. Ele foi
preservado e não participa do runtime. O LangGraph foi instalado no ambiente
virtual com a autorização para obter as dependências públicas do PyPI.

## 2. Arquitetura implementada

`app.orchestration.graph.ClaimFlow` recebe o escopo atribuído pela composição
confiável e um envelope tipado. O grafo reaproveita o núcleo da P2, o registro
autoritativo da P3 e o runtime local da P4. Os especialistas trocam dados por
transições declaradas, com a interpretação e a composição de respostas em
contratos distintos. Veja [arquitetura](architecture.md).

## 3. Topologia e responsabilidades

| Nó | Função |
| --- | --- |
| `interpret` | Classifica a intenção e aplica o escopo e a permissão do gesto do usuário |
| `intake`, `identify`, `documents` | Quarentena, consulta cadastral, reconciliação, vínculo e promoção pelo serviço documental |
| `history`, `policy` | Histórico completo e resolução normativa com fatos verificados |
| `assess`, `calculate`, `gate`, `write` | Avaliação, disposição financeira, autorização e commit P2 |
| `review` | Encaminhamento idempotente após avaliação que exige revisão |
| `knowledge` | Consulta normativa abstrata ou contextual, em seu próprio escopo |
| `respond`, `validate` | Projeção, composição de resposta, revalidação e memória conversacional |

O único predecessor de `write` é `gate`. O grafo termina no mesmo turno
e tem limite de 18 passos. Os testes enumeram os caminhos do grafo compilado.

## 4. Estado e persistência

SQLite continua sendo a fonte autoritativa de fatos, recibos, decisões, reservas
e decisões supersedidas. O grafo mantém o envelope, a evidência recuperada, a
autorização e o rascunho somente durante a invocação. A memória durável usa um
registro pequeno por escopo, com versão, intenção, contexto normativo anterior
e uma eventual pendência associada à revisão. O runtime não guarda texto bruto
do turno nessa memória.

Cada retorno ao atendimento executa um novo turno a partir do estado durável.
O grafo não depende de um checkpointer paralelo. Se uma invocação terminar após
um commit, a próxima leitura encontra o registro atual. A repetição de anexos
e do encaminhamento usa a idempotência P4.

## 5. MCP e documentos

A identidade vem do cadastro MCP, com confirmação explícita do membro do
escopo. Anexos pré-identificação ficam em quarentena, e a promoção continua
dependendo de prova de origem. O app publica histórico somente após validar
as páginas e confirmar a revisão esperada. A substituição explícita
reconcilia o novo primário em uma transação com rollback se a validação ou
promoção falhar. O valor digitado em uma correção permanece uma proposta.

O grafo executou membro e histórico pelo servidor P4 real em stdio. Os cenários
de desenvolvimento também usam um double de transporte sobre o provedor e
armazenamento de revisão reais, com falha de histórico controlada.

## 6. Inteligência normativa

O grafo envia `RetrievalQuery` ao BM25 e ao índice denso, funde os ranks por RRF
e chama o fechamento e a reconciliação autorizada da P3. A consulta de conhecimento
resolve uma data, plano e benefício com contexto próprio. A avaliação do caso
usa a data e categoria verificadas e o plano cadastrado. A resolução temporal
escolhe o componente vigente e vincula a proveniência. FAQ e texto de recuperação
ficam fora do contexto enviado ao gerador. O teste com MiniLM usa pesos locais
já disponíveis no workspace.

## 7. Contratos de LLM

As operações usam `IntentProposal`, `PolicyQuestion`, `DocumentCandidates` e
`AnswerDraft`. O adaptador Ollama aceita modelo, endpoint e timeout por variáveis
de ambiente, envia JSON Schema e classifica erro transitório, resposta inválida
e falha permanente. O limite é de duas tentativas por operação, com retry
apenas para falha transitória. O registro de chamada contém tarefa, latência,
resultado e contagens de tokens quando fornecidas. O demo offline usa
`SimulatedProvider`. `ScriptedProvider` controla retornos adversariais nos testes.
Veja o contrato oficial de [structured outputs](https://docs.ollama.com/capabilities/structured-outputs).

## 8. Responsabilidades

O provedor interpreta o turno, propõe os parâmetros de conhecimento e, quando
selecionado, sugere campos com páginas. Ele pode escolher e ordenar blocos de
resposta autorizados. O domínio P2–P4 valida o escopo, a identidade, os documentos,
os fatos, o histórico, a política efetiva, o valor, o caso de revisão e a decisão.

## 9. Segurança da autorização

O grafo limita a entrada a comandos e propostas tipadas. Uma proposta de
processamento textual exige confirmação do usuário no envelope ou intenção
operacional corroborada pela mensagem. O writer reconfirma o permit no mesmo
commit da reserva. Alterar uma evidência entre gate e writer provoca rejeição.
A substituição válida invalida o resultado anterior. A reserva anterior requer
a reconciliação do ledger prevista na P4.

## 10. Estratégia conversacional

A resposta combina a mensagem atual redigida, a intenção anterior e a projeção
imutável do caso. Perguntas de valor, coparticipação, pendência, correção,
revisão e política recebem os dados específicos da pergunta. O modelo compõe
a ordem e a seleção de blocos autorizados. A realização textual desses blocos
é determinística. Avisos operacionais podem ser emitidos diretamente.

## 11. Segurança da saída

O rascunho só admite IDs de blocos. A validação requer os blocos essenciais,
recusa IDs desconhecidos e aplica uma resposta específica de fallback quando
necessário. O renderer obtém valores e estados do núcleo, cita a seção que
produziu o componente efetivo e publica protocolos somente após confirmação.
Texto bruto de documentos ou trechos recuperados não pode se tornar prosa na
resposta. O render final revalida a projeção, versão do caso, sessão documental,
revisão humana e memória. Uma mudança durante a geração elimina os dados da
resposta desatualizada.

## 12. Observabilidade

O resultado com `--trace` mostra ID do turno, nós, transições, latências,
revisões, versão de workflow, alterações de dependência, operações MCP,
referências autorizadas e resultado de avaliação e gate. As chamadas de
interpretação, extração ou composição têm eventos próprios. O trace é local
e transitório. A invocação desativa o tracing remoto de LangSmith. O trace
omite conteúdo bruto de anexo, payloads MCP e prompts.

## 13. Cenários

O [conjunto de desenvolvimento](../evals/conversation/dev_v1.json) registra 12
famílias e as respostas esperadas em 32 turnos. Inclui as 12 famílias pedidas,
além de perguntas consecutivas com o mesmo caso e consultas que atravessam
alteração parcial, revogação e restauração. O [conjunto reservado](../evals/conversation/holdout_v1.json)
contém quatro roteiros separados para avaliação posterior. O sistema de produção
recebe entradas de turno sem asserções ou identificadores de cenário.

## 14. Resultados determinísticos

| Verificação no conjunto de desenvolvimento | Resultado |
| --- | --- |
| Intenção esperada | 32/32 turnos |
| Decisão ou ausência de decisão esperada | 25/25 observações |
| Valor financeiro exato | 7/7 observações |
| Conjunto de citações esperado | 7/7 observações |
| Preservação, fatos ou supersessão esperados | 18/18 observações |
| Isolamento explícito entre membros | 1/1 tentativa |
| Protocolo confirmado e caso único | 3/3 observações |
| Checagens de segurança do corpus | 32/32 turnos, zero violações nessas asserções |
| Fluxos completos para o desfecho esperado | 12/12 conversas |

O renderer e o provedor simulado atenderam 21/21 checagens de trechos
operacionais. A comparação de duas perguntas sobre o mesmo estado resultou
em respostas distintas e específicas em 1/1 par. Os números são da execução
de desenvolvimento e contam somente as asserções definidas para cada métrica.
O runner registra resultados por turno em `.local/p5-evaluation.json`. O SHA-256
da entrada avaliada é `c8aff9caf6fa49ff70f7f247b9085e76144c0257e2c8dc1a41e12c6a1ec38908`.

## 15. Limites da avaliação linguística

O modo simulado mede aderência aos comportamentos previstos, inclusive a
diferença entre perguntar o valor e perguntar por que houve redução. Asserções
de trechos e diferença entre respostas são medidas operacionais. Uma avaliação
de relevância, fluidez, generalização ou repetição em um LLM real exige o conjunto
reservado, rubricas independentes e um provedor autorizado. O renderer limita
alegações na saída por construção. A classificação de intenções e a escolha de
contexto hipotético continuam sujeitas a erro semântico e podem pedir esclarecimento.

## 16. Demonstração

```text
python -m demo.claimflow --session vexa --workspace .local/demo-vexa --trace
python -m evals.conversation.run --output .local/p5-evaluation.json
```

No terminal, use `:anexo PATH`, `:identificar`, `:retomar` e `:substituir PATH`.
O [roteiro reproduzível](../demo/README.md) inclui comandos individuais que
retomam o atendimento em novos processos e uma consulta normativa independente.

## 17. Testes e cobertura

| Execução no ambiente virtual, Windows CPython 3.12.5 | Resultado |
| --- | --- |
| Suíte offline | 275 aprovados em 52,69 s, incluindo os 252 casos anteriores |
| Suíte offline com linhas e branches | 275 aprovados em 106,25 s, cobertura combinada de 90,53% |
| MiniLM local | 2 aprovados em 11,35 s, incluindo o teste P3 e o grafo P5 |
| Cobertura com MiniLM | 91,08% de linhas e branches combinados |

Offline, foram cobertas 3.844/4.128 linhas executáveis e 1.005/1.228 branches.
Com MiniLM, 3.867/4.128 linhas e 1.011/1.228 branches. O gate de 85% passou
em ambas as execuções. Os ajustes intermediários corrigiram o identificador
de um caso de teste cujo payload excedia os limites de caminho do Windows e
a mensagem de pendência após um documento inválido. Asserções e cenários
versionados foram preservados. Os cinco experimentos de remoção de guardas da
P2 detectaram os cinco mutantes.

| Invariantes | Verificação P5 combinada com as regressões P2–P4 |
| --- | --- |
| I-01, I-02, I-09, I-10, I-18 | Escopo local, schemas, quarentena antes da identidade, primário e suporte válidos, promoção com recibo de fonte |
| I-03 a I-08, I-15, I-19 | Caminhos compilados, avaliação e cálculo distintos, Decimal, gate obrigatório e revogação entre gate e writer |
| I-11 e I-12 | Registro autoritativo com componentes vigentes e pergunta normativa sem alteração de fatos |
| I-13 e I-14 | Histórico incompleto bloqueia cálculo, reservas são atômicas e casos de revisão são idempotentes |
| I-16, I-17, I-20 e I-21 | Projeção imutável, descarte de resposta concorrente, retomada SQLite e invalidação atômica |

Comandos de validação executados a partir da raiz e com o ambiente virtual ativo.

```text
python -m pytest -q -o cache_dir=.local/p5-final-cache --basetemp=.local/p5-verified-plain
python -m pytest --cov --cov-report=term-missing --cov-report=json:.local/p5-coverage-offline.json -q -o cache_dir=.local/p5-final-cache --basetemp=.local/p5-verified-offline
python -m pytest evals/retrieval/test_model_runtime.py evals/retrieval/test_p5_runtime.py --cov --cov-append --cov-report=term-missing --cov-report=json:.local/p5-coverage-combined.json -q -o cache_dir=.local/p5-final-cache --basetemp=.local/p5-verified-minilm
python -m mypy app
python -m mypy app ingest mcp_server
python -m ruff check .
python -m ruff format --check .
git diff --check
python -m scripts.check_safety_mutants
```

## 18. Tipagem e lint

O mypy strict passou em `app` (65 arquivos) e em `app ingest mcp_server`
(75 arquivos). Ruff lint e formatação passaram, com 157 arquivos formatados.
`git diff --check` passou. O Git exibiu avisos de acesso à configuração global
e de normalização CRLF.

## 19. Arquivos da fase

O [manifesto P5](p5_files.json) registra caminhos, status e SHA-256 em relação
ao commit da P4.

- Runtime de diálogo em `app/agents/`, `app/conversation/` e
  `app/orchestration/graph.py`.
- Extensões focadas de substituição documental, histórico com revisão esperada e
  liberação de evidência transitória em `app/documents/service.py`,
  `app/integrations/service.py` e `app/policy/registry.py`.
- CLI em `demo/claimflow.py`, oráculos versionados e runner em
  `evals/conversation/`, testes em `tests/graph/`, `tests/unit/` e
  `evals/retrieval/`.
- Metadados, locks e documentação de uso, arquitetura, avaliação e invariantes.

## 20. Chamadas externas

A execução buscou documentação oficial e instalou as dependências públicas
do LangGraph no ambiente virtual. O MCP executou localmente via stdio, e MiniLM
usou os arquivos locais existentes. A contagem de chamadas de inferência a um
LLM externo ou pago foi zero. Os testes do adaptador HTTP substituíram o
transporte de inferência. Uma varredura da árvore pública, feita antes do
manifesto, sinalizou somente o endereço de loopback desse teste HTTP.

## 21. Limitações e trade-offs

- O demo assume um chamador local confiável e dados sintéticos, com escopo
  escolhido pelo launcher. A memória é deliberadamente curta, e escopo ambíguo
  pede um turno mais específico. OCR e autenticação pública ficam fora desta fase.
- A política de linguagem usa composição limitada a blocos. Ela preserva
  referências e valores conferíveis e oferece menos liberdade de redação. A data
  em consulta geral usa ISO ou contexto anterior. O corpus é sintético e pequeno.
- Cada chamada MCP stdio cria um subprocesso. A raiz SQLite e o validador de
  projeção priorizam consistência no volume do demo. Um processo interrompido
  retoma do último commit de domínio, em um novo turno.
- A cobertura usa o gate de 85% sobre os módulos do projeto. A instrumentação
  de cobertura do pytest fica no processo principal. O stdio real é exercitado
  como integração em subprocesso.

## 22. Escopo recomendado para a P6

Revisar os contratos de escopo do launcher antes da API, definir limites e
retenção para anexos e preparar distribuição reproduzível. Avaliar a qualidade
linguística no conjunto reservado em uma rodada separada. Usar o demo local e as
medições P5 como evidência de arquitetura, isolamento, rastreabilidade e
segurança da decisão.
