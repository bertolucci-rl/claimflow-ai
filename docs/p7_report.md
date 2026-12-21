# P7 — Portfolio and public release

## Resumo executivo

O candidato à versão `v0.1.0` está preparado no clone independente
`claimflow-ai-public`. A documentação apresenta a aplicação local, a cadeia
de evidência e decisão e as avaliações com seus denominadores. A P7 adiciona
a licença MIT aprovada pelo proprietário e mantém o comportamento da
aplicação. O commit final, o push e a release aguardam revisão humana.

## Histórico e auditoria de publicação

O histórico original da P6 terminou em `c1d5280`. A primeira auditoria encontrou
um endereço pessoal nos campos de autor e committer dos seis commits. O clone
foi criado com `--no-local --single-branch --no-tags`. A identidade autorizada
foi configurada localmente e aplicada aos dois campos no clone. As mensagens,
as datas, a ordem de parentesco e as seis árvores foram preservadas.

| Fase | Original | Clone público | Árvore Git preservada |
| --- | --- | --- | --- |
| P1 | `8122511` | `59e8fd1` | `754fa85d6990` |
| P2 | `409375c` | `70d059d` | `b8e0ac37192a` |
| P3 | `a0f4143` | `be9c4d7` | `62f2b5b54c49` |
| P4 | `19830d7` | `3e631c5` | `a7174a5b88f5` |
| P5 | `0d468b8` | `bd3167c` | `d6d763582928` |
| P6 | `c1d5280` | `ab77d8f` | `12bc241b23d5` |

- `git fsck --full --strict --no-reflogs` passou. O clone tem somente
  `refs/heads/main`, com armazenamento de objetos próprio, sem alternates.
  O remote vinculado à origem local foi retirado do clone.
- A verificação examinou os commits e os 290 blobs distintos do histórico
  alcançável. O endereço anterior está ausente do histórico e dos arquivos
  candidatos. Os objetos de commit substituídos foram podados no clone.
- A inspeção de caminhos e padrões não encontrou credenciais ativas,
  `.env` real, bases SQLite, logs, caches ou pesos nos objetos publicáveis
  e nos arquivos candidatos. `.env.example` tem o campo de chave vazio.
  O scanner sinalizou PNGs e URLs documentadas de loopback. As quatro
  capturas da aplicação foram examinadas visualmente e mostram dados sintéticos.
- Um arquivo provisório de oito avisos sobre finais de linha foi removido da
  árvore candidata. O artefato histórico contém avisos com caminhos relativos.
- HEAD, referências e estado do working tree do original foram cotejados
  antes e depois. O relatório original teve o mesmo SHA-256. O Git global
  ficou fora do escopo da configuração.

A varredura de padrões não prova autoria ou ausência de paráfrases.
A P1 registrou a exclusão dos materiais do projeto anterior; o material
privado de origem ficou fora da comparação da P7. As [notas da P1](p1_report.md)
e a [auditoria de sanitização da P3](sanitization_p3.md) descrevem esse escopo.

## Licenciamento

A [licença MIT](../LICENSE) cobre o código e a documentação originais, por
aprovação do proprietário. A revisão dos cinco lockfiles e dos metadados
instalados identificou licenças MIT, BSD, Apache-2.0, PSF e MPL-2.0, entre
outras permissivas. Dependências são instaladas separadamente e mantêm
suas próprias licenças. O repositório distribui o Dockerfile e as instruções
de obtenção de pesos. Uma publicação de imagem, wheels ou pesos exigirá
revisar os avisos dos componentes efetivamente redistribuídos.
[MIT](https://opensource.org/license/mit), [MPL 2.0](https://www.mozilla.org/en-US/MPL/2.0/FAQ/),
[MiniLM](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2),
[Qwen3.5-2B](https://huggingface.co/Qwen/Qwen3.5-2B)

## Documentação e evidências

- [README em inglês](../README.md) com arquitetura, resultados, Quickstart,
  Docker, configuração Ollama, segurança, limites e autoria.
- Cinco diagramas Mermaid, incluindo os [diagramas de engenharia](diagrams.md)
  e a visão geral no README. Todos renderizados no Chromium. O diagrama do
  LangGraph foi comparado às 26 rotas declaradas no código.
- Capturas reais aprovadas para revisão. [Desktop com autorização e trace](screenshots/p6-desktop.png),
  [quarentena mobile](screenshots/p6-mobile.png),
  [proveniência e conversa](screenshots/p7-evidence.png) e
  [revisão com protocolo](screenshots/p7-review.png). As duas últimas foram
  produzidas na P7 com a API real no modo offline. As quatro imagens cobrem
  a demonstração estática.
- [Material de portfólio](portfolio.md) com descrições em dois idiomas,
  LinkedIn e GitHub, pitches e perguntas de entrevista.
- [Roadmap pós-release](roadmap.md#after-v010) com roteamento, políticas
  abertas, alternativas documentais, avaliação, autenticação e operação.

## Resultados consolidados

| Camada | Evidência |
| --- | --- |
| Regressão automatizada | Na P7, 298 testes offline e 3 testes MiniLM local passaram. Os cinco experimentos de remoção de guardas detectaram a falha esperada. |
| E2E determinístico | A P7 repetiu o holdout P6 através do FastAPI, LangGraph, SQLite e MCP sintético. 14/14 cenários, 57 turnos, 13/13 valores exatos, 6/6 conjuntos de citações e 7/7 verificações temporais. |
| Diálogo simulado | 21/21 verificações de intenção e relevância operacional no holdout. Afirmações sobre estados e provas foram verificadas pela rubrica. |
| Retrieval | P3 usa 32 consultas, oito políticas e 21 seções. A repetição P7 com o mesmo MiniLM local reproduziu métricas, rankings e scores de BM25, dense e fusão híbrida. As latências variaram. |
| Inferência real | Na P6, Qwen3.5 2B com Ollama local atendeu conteúdo e citações em 3/3 turnos e a classe exata de intenção em 2/3. A P7 reutiliza esse registro. |

Recall@5 foi 0,8333, 0,8724 e 0,9245 para BM25, dense e híbrido,
respectivamente. BM25 teve maior Recall@1 e MRR@5. Ver a
[metodologia e os resultados de retrieval](retrieval_evaluation.md).
A [rubrica P6](../evals/application/RUBRIC.md) e o
[relatório P6](p6_report.md) registram amostras, critérios e limites.
Os resultados descrevem esses cenários sintéticos. A avaliação linguística
independente permanece pendente.

Na avaliação manual posterior à P6, o sistema especificou documentos
pendentes e explicou a ausência de um valor autorizado. A resposta foi
genérica quando a pessoa perguntou por alternativas à falta do comprovante.
A limitação está documentada no README e no roadmap. A aplicação continua
restrita a dados sintéticos e sessões locais, com SQLite e um worker
Uvicorn. Um deployment acessível por rede exige autenticação de pessoas,
autorização por conta, retenção e revisão de segurança.

## Validação da P7

Ambiente novo no clone, Windows CPython 3.12.5. O Quickstart usou instalação
por `requirements-app.lock` e smoke HTTP que inicia `python -m app.api`.
Após instalar os locks de desenvolvimento e validação, `pip check` passou.

| Comando ou verificação | Resultado |
| --- | --- |
| `python -m pytest --cov --cov-report=term` | 298 aprovados. Cobertura combinando linhas e branches de 91,01%, 4.420/4.729 linhas e 1.069/1.302 branches. |
| `python -m pytest evals/retrieval -m minilm --cov --cov-append` | 3 aprovados com pesos locais verificados. Cobertura consolidada de 91,49%, 4.443/4.729 linhas e 1.075/1.302 branches. |
| `python -m mypy app` e `python -m mypy app ingest mcp_server` | Aprovados com strict, 71 e 81 arquivos. |
| `python -m ruff check .`, `python -m ruff format --check .` | Aprovados. Um import fora de ordem no avaliador herdado foi corrigido. O holdout foi reexecutado com o ajuste. |
| `git diff --check` | Aprovado. Os arquivos de documentação adicionados também foram inspecionados para whitespace e links relativos. |
| `python -m scripts.check_safety_mutants` | 5/5 guardas detectadas. |
| `python -m scripts.smoke_api` | Saúde, readiness, upload, decisão autorizada, trace e persistência após reiniciar o Uvicorn. |
| `python -m scripts.check_browser` | Chromium desktop 1440×900 e mobile 390×844. Inclui retomada, revisão, correção e isolamento de contextos. |
| Docker Compose local | Config, build, startup e readiness aprovados. O smoke confirmou decisão e persistência após reiniciar o container. O serviço de teste foi parado. |
| GitHub Actions | YAML revisado localmente, com jobs offline e Docker e gate de cobertura de 85%. Execução hospedada pendente do primeiro push. |

A dependência de telemetria do FastAPI emitiu um aviso de depreciação
nos testes. Durante a verificação do navegador houve uma tentativa
interrompida por reset da conexão na retomada e outra com bloqueio
temporário do banco na limpeza pelo Windows. O comando documentado passou
na repetição. A instalação consultou o PyPI e a verificação visual usou
Mermaid 11.12.2 servido por CDN pública. Foram usados Chromium e pesos
MiniLM já disponíveis. A P7 não executou Qwen ou inferência paga.

## Arquivos

O [manifesto P7](p7_files.json) lista os caminhos e os hashes dos arquivos
criados e modificados, além do arquivo removido. Além dos materiais de
apresentação, a fase corrigiu o comando de ativação PowerShell no guia de
operações e ordenou imports do avaliador. A revisão recorreu ao runtime, aos prompts, às dependências e ao workflow
CI validados na P6.
`v0.1.0` identifica a release GitHub. Os identificadores internos de
desenvolvimento e OpenAPI seguem a versão da aplicação P6.

## Checklist para publicação

- [x] Corrigir identidade e auditar o histórico do clone isolado.
- [x] Aprovar MIT e revisar as licenças das dependências.
- [x] Revisar documentação, capturas, testes e resultados da P7.
- [ ] Revisar o diff final e aprovar o commit e a criação do repositório.
- [ ] Fazer o primeiro push de `main` e conferir a CI hospedada no SHA enviado.
- [ ] Autorizar e criar a tag e a release `v0.1.0`.

## Comandos recomendados

Executar no clone público após revisar os arquivos. Confirmar que
`git status` mostra somente as mudanças do manifesto. A identidade local
já foi configurada com o nome público e o e-mail `noreply`.

```powershell
git status --short
git add -u
git add -- docs/diagrams.md docs/portfolio.md docs/p7_report.md docs/p7_files.json docs/screenshots/p7-evidence.png docs/screenshots/p7-review.png
git diff --cached --check
git diff --cached --stat
git commit -m "docs: prepare ClaimFlow AI v0.1.0"
```

Após aprovar a criação do GitHub público, conferir a conta e o remote.

```powershell
gh auth status
gh repo create bertolucci-rl/claimflow-ai --public --description "Evidence-driven claims orchestration with hybrid policy retrieval and deterministic decision controls."
git remote add origin https://github.com/bertolucci-rl/claimflow-ai.git
git remote get-url --push origin
git push -u origin main
gh run list --repo bertolucci-rl/claimflow-ai --workflow ci.yml --branch main --commit (git rev-parse HEAD)
$claimflowCiRunId = Read-Host "ID do workflow para o commit candidato"
gh run watch $claimflowCiRunId --repo bertolucci-rl/claimflow-ai --exit-status
```

Confirmar a aprovação da CI para esse SHA antes de publicar a release.

```powershell
git tag -a v0.1.0 -m "ClaimFlow AI v0.1.0"
git push origin refs/tags/v0.1.0
gh release create v0.1.0 --repo bertolucci-rl/claimflow-ai --verify-tag --title "ClaimFlow AI v0.1.0" --notes "First public release of the local ClaimFlow AI demo with synthetic claims, hybrid policy retrieval and deterministic decision authorization."
```
