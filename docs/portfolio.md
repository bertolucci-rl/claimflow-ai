# ClaimFlow AI portfolio material

## Currículo

**Português.** Desenvolvi uma aplicação local de análise de reembolsos
sintéticos com LangGraph, FastAPI, SQLite e MCP. Integrei busca híbrida por
políticas e resolução temporal a um motor determinístico de verificação,
cálculo e autorização. Validei 14 cenários reservados em 57 turnos HTTP,
com testes de persistência e cinco experimentos de remoção de guardas.

**English.** Built a local claims orchestration application with LangGraph,
FastAPI, SQLite and MCP. Integrated hybrid policy retrieval and temporal
resolution with a deterministic verification, calculation and authorization
pipeline. Verified 14 held-out scenarios across 57 HTTP turns and exercised
restart persistence and five safety guard-removal experiments.

## LinkedIn

Construí o ClaimFlow AI para investigar como usar um LLM para interpretar uma solicitação com controles
determinísticos para a decisão financeira.
A aplicação usa LangGraph para coordenar o atendimento, MCP para consultar
um cadastro fictício e BM25 + MiniLM para recuperar políticas. O cálculo e a
autorização são determinísticos e vinculados à revisão da evidência.
A interface local mostra a fonte da regra aplicada, o percurso do grafo e
a invalidação de decisões quando um documento é substituído.

A demonstração usa um domínio inteiramente sintético e funciona offline.
A avaliação reservada cobriu 14 cenários em 57 turnos HTTP. Também testei três
turnos com Qwen local, incluindo um caso em que a intenção foi classificada
incorretamente. A avaliação linguística independente segue como trabalho futuro.

## GitHub About

Evidence-driven claims orchestration with LangGraph, hybrid policy retrieval,
synthetic MCP integrations and deterministic decision authorization.

**Topics:** `ai-engineering`, `langgraph`, `rag`, `fastapi`,
`model-context-protocol`, `sqlite`, `llm-evaluation`, `python`.

## Pitch de 30 segundos

O ClaimFlow AI é uma aplicação local para analisar pedidos de reembolso em um
domínio fictício. O LangGraph coordena o atendimento. O modelo interpreta a
pergunta, a busca híbrida encontra evidências e um núcleo determinístico verifica,
calcula e autoriza o resultado. Posso demonstrar na interface a aprovação de
um caso e a invalidação da decisão depois de substituir um documento, com
proveniência e trace visíveis.

## Pitch de dois minutos

Um pedido pode chegar sem identificação, com um documento de apoio errado ou
com uma despesa regida por uma versão anterior da política. O ClaimFlow AI
modela esses casos em um domínio fictício de reembolsos para cursos e ferramentas.
A interface envia turnos a uma API FastAPI. Um grafo LangGraph encaminha a
solicitação para processamento, consulta de política ou resposta de leitura.

Os documentos ficam em quarentena até a confirmação da identidade pelo MCP
sintético. Campos extraídos são candidatos. A promoção exige evidência da
fonte e vínculos corretos. Na consulta normativa, BM25 e MiniLM ajudam a
encontrar trechos. O registro de eventos e o resolvedor temporal determinam
qual componente da política vale para data, benefício e plano. Isso cobre
alterações parciais e situações de revogação e restauração.

A verificação emite recibos vinculados à revisão da evidência. O cálculo usa
Decimal. O gate autoriza um resultado exato e o writer confere novamente o
permit dentro da transação SQLite. Uma troca de documento invalida a decisão
dependente, e o valor antigo deixa de aparecer como vigente. A interface
exibe o percurso executado e a proveniência usada para explicar o resultado.

Eu separo as avaliações. O holdout sintético testou 14 cenários em 57 turnos
HTTP; os 13 valores esperados coincidiram. Em 32 consultas normativas de
desenvolvimento, a fusão híbrida aumentou Recall@5 em relação ao BM25 e ao
MiniLM isolados. No teste exploratório com Qwen local, a classificação exata funcionou em dois de três turnos. Esse limite informa o próximo trabalho,
que é avaliação linguística independente antes de ampliar a automação.

## Decisões para discutir em entrevista

| Decisão | Trade-off |
| --- | --- |
| Autoridade em regras versionadas | Requer modelar eventos e suas relações. A escolha da regra é explicável e pode ser testada com datas-limite. |
| Autorização vinculada à revisão | Aumenta o trabalho de modelagem do estado. Impede que um resultado calculado para evidência anterior seja escrito depois de uma correção. |
| SQLite para o runtime local | Simplifica a demonstração e permite verificar transações e retomada. O modelo de concorrência deve ser revisto para múltiplos workers. |
| Composição da resposta por blocos | Limita a flexibilidade da conversa. Valores, citações e referências são renderizados a partir do estado publicável. |
| Avaliações independentes por camada | Associa uma falha à etapa correta. Exige conjuntos e denominadores explícitos para recuperação, domínio, integração e linguagem. |

## Perguntas técnicas

**O que impede um LLM de aprovar uma solicitação?** O modelo propõe intenção,
campos e um plano de resposta. O writer exige uma autorização gerada pelo gate
e revalida recibos e dependências no commit. Essas capacidades são emitidas pelos componentes determinísticos.

**O que acontece quando duas solicitações disputam o limite anual?** A
autorização usa a versão do ledger do membro e período. A escrita reavalia
essa dependência ao reservar valor na mesma transação, permitindo detectar um
resultado que ficou desatualizado.

**Por que combinar BM25 e MiniLM?** A amostra P3 mostrou Recall@5 de 0,8333 para
BM25, 0,8724 para MiniLM e 0,9245 para a fusão. BM25 liderou em Recall@1.
Esses números descrevem as 32 consultas avaliadas. A resolução temporal
continua dependente do registro de eventos.

**Como demonstrar que o gate importa?** Cinco mutações removem guardas
de autorização em cópias descartáveis. Os testes associados devem falhar
quando a guarda é removida. O projeto também exercita resultados obsoletos,
sessões isoladas e retomada após reinício pelas fronteiras HTTP e SQLite.

**O que falta para publicar como serviço?** O projeto está preparado como
código para demonstração local. Um serviço acessível por outra rede exigiria
autenticação de pessoas, autorização por conta, proteção de dados, controles
operacionais e uma avaliação linguística mais ampla.

[Relatório da P6](p6_report.md) · [Avaliação de retrieval](retrieval_evaluation.md)
· [Diagramas](diagrams.md)
