# ImpactReview - Implementation Checklist

## Status geral

- Projeto: ImpactReview
- Linguagem: Java 17
- Build: Maven
- Última atualização: 2026-11-02 13:35
- Etapa atual: Auditoria final
- Build atual: PASS
- Testes atuais: PASS
- Itens concluídos: 59/59, sem contar os dois marcadores da legenda

## Legenda

- [ ] Pendente
- [x] Concluído e verificado
- Status: PARCIAL - implementação incompleta
- Status: BLOQUEADO - existe impedimento registrado

## Fase 0 - Preparação

- [x] Ler o prompt completo e registrar o escopo
  - Status: CONCLUÍDO
  - Arquivos: `IMPLEMENTATION_CHECKLIST.md`
  - Testes: não aplicável
  - Evidência: este arquivo foi criado antes do código de produção e depois reconciliado com o código e os testes
  - Observações: escopo limitado ao MVP descrito no prompt

## Fase 1 - Maven e estrutura

- [x] Criar `pom.xml` Java 17 com Maven
  - Status: CONCLUÍDO
  - Arquivos: `pom.xml`
  - Testes: suíte Maven
  - Evidência: `mvn clean package` em 2026-11-02 13:35, BUILD SUCCESS, bytecode release 17
  - Observações: sem Spring Boot
- [x] Declarar dependências obrigatórias
  - Status: CONCLUÍDO
  - Arquivos: `pom.xml`
  - Testes: suíte Maven
  - Evidência: JavaParser 3.25.10, Symbol Solver, JGit 6.9.0, Jackson 2.17.2, Picocli 4.7.6, JUnit 5.11.4, SLF4J 2.0.16
  - Observações: `slf4j-api` foi fixado em 2.0.16 para o binding simple funcionar
- [x] Criar `.gitignore` e `.env.example`
  - Status: CONCLUÍDO
  - Arquivos: `.gitignore`, `.env.example`
  - Testes: não aplicável
  - Evidência: arquivos presentes na raiz; `output/`, `demo-repo/` e `.env` estão ignorados
  - Observações: nenhuma

## Fase 2 - CLI

- [x] Implementar entrada da aplicação e subcomando `review`
  - Status: CONCLUÍDO
  - Arquivos: `src/main/java/br/edu/impactreview/Main.java`, `src/main/java/br/edu/impactreview/cli/ReviewCommand.java`
  - Testes: execução do jar no demo
  - Evidência: `java -jar target/impact-review.jar review --repo demo-repo --base HEAD~1 --head HEAD --mode both --depth 1 --dry-run` terminou com código 0
  - Observações: `--output` extra, padrão `output`
- [x] Aplicar defaults `--mode both` e `--depth 1`
  - Status: CONCLUÍDO
  - Arquivos: `src/main/java/br/edu/impactreview/cli/ReviewCommand.java`
  - Testes: execução do jar
  - Evidência: `report.md` do dry-run registra mode `both` e depth 1 quando os dois são informados; os defaults estão em `defaultValue` do Picocli
  - Observações: modo inválido e depth menor que 1 abortam com erro legível

## Fase 3 - Extração do Git Diff

- [x] Implementar `DiffExtractor` com JGit
  - Status: CONCLUÍDO
  - Arquivos: `src/main/java/br/edu/impactreview/git/DiffExtractor.java`, `src/main/java/br/edu/impactreview/git/GitRepository.java`
  - Testes: `ExperimentalIsolationTest`
  - Evidência: dry-run registrou `1 Java files changed` e gerou `output/diff.patch` só com `ShippingService.java`
  - Observações: arquivos não Java são contados e ficam fora do patch
- [x] Implementar `DiffParser` e `ChangedLine`
  - Status: CONCLUÍDO
  - Arquivos: `src/main/java/br/edu/impactreview/git/DiffParser.java`, `src/main/java/br/edu/impactreview/git/ChangedLine.java`
  - Testes: `DiffParserTest#parsesAddedLinesAndIgnoresNonJavaAndDeletions`, `DiffParserTest#keepsSeparateRangesWhenContextBreaksThem`
  - Evidência: 2 testes PASS dentro dos 22 da suíte
  - Observações: deleção pura e arquivo removido não geram range no HEAD
- [x] Salvar `output/diff.patch`
  - Status: CONCLUÍDO
  - Arquivos: `src/main/java/br/edu/impactreview/output/ArtifactWriter.java`, `output/diff.patch`
  - Testes: `ExperimentalIsolationTest#dryRunKeepsCheckoutServiceOutOfC1`
  - Evidência: o patch do demo contém a troca de `double` para `int` em `calculateFee` e não contém `CheckoutService`
  - Observações: nenhuma

## Fase 4 - JavaParser e análise do projeto

- [x] Descobrir `src/main/java` e configurar Symbol Solver
  - Status: CONCLUÍDO
  - Arquivos: `src/main/java/br/edu/impactreview/analysis/JavaProjectAnalyzer.java`
  - Testes: `CallGraphBuilderTest#checkoutServiceCallsShippingFee`
  - Evidência: o demo analisou 4 métodos a partir de `samples/ecommerce-template` e de `demo-repo`
  - Observações: `CombinedTypeSolver` com `JavaParserTypeSolver` e `ReflectionTypeSolver`
- [x] Continuar quando um símbolo não puder ser resolvido
  - Status: CONCLUÍDO
  - Arquivos: `src/main/java/br/edu/impactreview/analysis/CallGraphBuilder.java`, `src/main/java/br/edu/impactreview/analysis/JavaProjectAnalyzer.java`
  - Testes: `CallGraphBuilderTest#fallsBackToAUniqueNameAndArityWhenResolutionFails`
  - Evidência: warning `Unsolved symbol in helper.run()` e a análise seguiu
  - Observações: arquivo Java inválido também gera warning e é ignorado

## Fase 5 - Detecção de métodos alterados

- [x] Implementar `ChangedMethodDetector`
  - Status: CONCLUÍDO
  - Arquivos: `src/main/java/br/edu/impactreview/analysis/ChangedMethodDetector.java`
  - Testes: `ChangedMethodDetectorTest`
  - Evidência: 3 testes PASS; no demo o log foi `Changed method: com.example.ShippingService#calculateFee(2)`
  - Observações: lê a versão HEAD pelo JGit; alteração fora de método gera warning
- [x] Identificador estável `ClassName#methodName(paramCount)`
  - Status: CONCLUÍDO
  - Arquivos: `src/main/java/br/edu/impactreview/model/MethodId.java`, `src/main/java/br/edu/impactreview/model/ChangedMethod.java`
  - Testes: `ChangedMethodDetectorTest#mapsChangedLinesToTheIntersectingMethod`
  - Evidência: id observado `com.example.ShippingService#calculateFee(2)`
  - Observações: sobrecargas com a mesma aridade colidem; ver pendências

## Fase 6 - Call Graph

- [x] Construir call graph em memória caller para callee
  - Status: CONCLUÍDO
  - Arquivos: `src/main/java/br/edu/impactreview/analysis/CallGraph.java`, `src/main/java/br/edu/impactreview/analysis/CallGraphBuilder.java`
  - Testes: `CallGraphBuilderTest`, `ImpactAnalyzerTest`
  - Evidência: `output/call-graph.json` tem a aresta `calculateOrderTotal(3)` -> `calculateFee(2)` com resolução `RESOLVED`; 4 métodos e 2 arestas no demo
  - Observações: sem Neo4j; chamadas da JDK não entram no grafo
- [x] Fallback heurístico por nome e quantidade de argumentos
  - Status: CONCLUÍDO
  - Arquivos: `src/main/java/br/edu/impactreview/analysis/CallGraphBuilder.java`
  - Testes: `CallGraphBuilderTest#fallsBackToAUniqueNameAndArityWhenResolutionFails`
  - Evidência: log `Heuristic resolution: demo.Caller#start(0) calls run(0)` e aresta `HEURISTIC`
  - Observações: chamada ambígua é omitida com warning

## Fase 7 - Change Impact Analysis

- [x] Implementar `ImpactAnalyzer` com profundidade e ciclos
  - Status: CONCLUÍDO
  - Arquivos: `src/main/java/br/edu/impactreview/analysis/ImpactAnalyzer.java`, `src/main/java/br/edu/impactreview/model/ImpactedMethod.java`
  - Testes: `ImpactAnalyzerTest#directCallerOfChangedMethodIsImpacted`, `ImpactAnalyzerTest#depthTwoIncludesCallersOfCallers`, `ImpactAnalyzerTest#cyclesAreVisitedOnce`
  - Evidência: 5 testes PASS; demo encontrou `CheckoutService#calculateOrderTotal(3)` na profundidade 1
  - Observações: depth 1 só sobe um nível
- [x] Excluir métodos já presentes no diff e limitar a 10
  - Status: CONCLUÍDO
  - Arquivos: `src/main/java/br/edu/impactreview/analysis/ImpactAnalyzer.java`
  - Testes: `ImpactAnalyzerTest#changedCallerIsNotRepeatedInTheImpactContext`, `ImpactAnalyzerTest#stopsAtTheConfiguredLimit`
  - Evidência: o teste do limite devolve 10 de 12 chamadores e registra `Impacted method limit of 10 reached`
  - Observações: limite padrão `ImpactAnalyzer.DEFAULT_LIMIT = 10`

## Fase 8 - Extração do contexto CIA

- [x] Implementar `ImpactContextExtractor`
  - Status: CONCLUÍDO
  - Arquivos: `src/main/java/br/edu/impactreview/analysis/ImpactContextExtractor.java`
  - Testes: `ImpactContextExtractorTest#rendersCallerSourceWithoutTheRestOfTheFile`
  - Evidência: `output/impact-context.txt` traz o fonte de `calculateOrderTotal` e a relação `CALLS`, sem o restante de um arquivo
  - Observações: o contexto não envia arquivos inteiros

## Fase 9 - Construção dos prompts C1/C2

- [x] System prompt único
  - Status: CONCLUÍDO
  - Arquivos: `src/main/java/br/edu/impactreview/prompt/ReviewPromptBuilder.java`
  - Testes: `ReviewPromptBuilderTest#c1DoesNotContainCheckoutServiceAndC2Does`, `ExperimentalIsolationTest#livePipelineUsesIndependentCalls`
  - Evidência: as duas chamadas HTTP do teste carregam o mesmo system prompt, com 943 caracteres
  - Observações: texto exigido pelo prompt do trabalho
- [x] Prompt C1 somente com o diff
  - Status: CONCLUÍDO
  - Arquivos: `src/main/java/br/edu/impactreview/prompt/ReviewPromptBuilder.java`, `output/prompt-c1.txt`
  - Testes: `ReviewPromptBuilderTest`, `ExperimentalIsolationTest#dryRunKeepsCheckoutServiceOutOfC1`
  - Evidência: `Select-String` em `prompt-c1.txt` não achou `CheckoutService`
  - Observações: C1 não recebe contexto CIA
- [x] Prompt C2 com diff e contexto estrutural
  - Status: CONCLUÍDO
  - Arquivos: `src/main/java/br/edu/impactreview/prompt/ReviewPromptBuilder.java`, `output/prompt-c2.txt`
  - Testes: `ReviewPromptBuilderTest`, `ExperimentalIsolationTest`
  - Evidência: `prompt-c2.txt` contém `CheckoutService.calculateOrderTotal()` e o diff de `ShippingService`
  - Observações: essa é a única diferença experimental

## Fase 10 - Dry Run

- [x] Implementar `--dry-run` sem chamada ao LLM
  - Status: CONCLUÍDO
  - Arquivos: `src/main/java/br/edu/impactreview/service/ReviewService.java`
  - Testes: `ExperimentalIsolationTest#dryRunKeepsCheckoutServiceOutOfC1`
  - Evidência: log `Dry-run enabled. The LLM will not be called.`; `review-c1.json` e `review-c2.json` não foram criados; nenhuma API key foi usada
  - Observações: prompts e artefatos estruturais são gravados

## Fase 11 - Testes

- [x] `DiffParserTest`
  - Status: CONCLUÍDO
  - Arquivos: `src/test/java/br/edu/impactreview/git/DiffParserTest.java`
  - Testes: `DiffParserTest`
  - Evidência: 2 testes, 0 falhas, na suíte de 22
  - Observações: associado à Fase 3
- [x] `ChangedMethodDetectorTest`
  - Status: CONCLUÍDO
  - Arquivos: `src/test/java/br/edu/impactreview/analysis/ChangedMethodDetectorTest.java`
  - Testes: `ChangedMethodDetectorTest`
  - Evidência: 3 testes, 0 falhas
  - Observações: inclui método aninhado e linha fora de método
- [x] `CallGraphBuilderTest`
  - Status: CONCLUÍDO
  - Arquivos: `src/test/java/br/edu/impactreview/analysis/CallGraphBuilderTest.java`
  - Testes: `CallGraphBuilderTest`
  - Evidência: 2 testes, 0 falhas, incluindo fallback `HEURISTIC`
  - Observações: associado às Fases 4 e 6
- [x] `ImpactAnalyzerTest` com `calculateOrderTotal` chamando `calculateFee`
  - Status: CONCLUÍDO
  - Arquivos: `src/test/java/br/edu/impactreview/analysis/ImpactAnalyzerTest.java`
  - Testes: `ImpactAnalyzerTest#directCallerOfChangedMethodIsImpacted`
  - Evidência: o teste devolve `com.example.CheckoutService#calculateOrderTotal(3)`
  - Observações: também cobre depth 2, ciclo, exclusão do diff e limite 10
- [x] `ImpactContextExtractorTest`
  - Status: CONCLUÍDO
  - Arquivos: `src/test/java/br/edu/impactreview/analysis/ImpactContextExtractorTest.java`
  - Testes: `ImpactContextExtractorTest`
  - Evidência: 1 teste, 0 falhas
  - Observações: associado à Fase 8
- [x] `ReviewPromptBuilderTest` prova que C1 não contém CheckoutService e C2 contém
  - Status: CONCLUÍDO
  - Arquivos: `src/test/java/br/edu/impactreview/prompt/ReviewPromptBuilderTest.java`
  - Testes: `ReviewPromptBuilderTest#c1DoesNotContainCheckoutServiceAndC2Does`
  - Evidência: 1 teste, 0 falhas
  - Observações: isolamento da variável experimental no construtor de prompt
- [x] Teste de pipeline do cenário demo
  - Status: CONCLUÍDO
  - Arquivos: `src/test/java/br/edu/impactreview/service/ExperimentalIsolationTest.java`
  - Testes: `ExperimentalIsolationTest`
  - Evidência: 3 testes, 0 falhas; dry-run, modo both e modo diff
  - Observações: o modo both confere chamadas HTTP independentes

## Fase 12 - Cliente LLM

- [x] Interface `LlmClient`
  - Status: CONCLUÍDO
  - Arquivos: `src/main/java/br/edu/impactreview/llm/LlmClient.java`
  - Testes: `OpenAiCompatibleLlmClientTest`
  - Evidência: a interface tem `review(systemPrompt, userPrompt)` e a implementação de teste passa
  - Observações: nenhuma
- [x] Cliente HTTP compatível com OpenAI via `java.net.http.HttpClient`
  - Status: CONCLUÍDO
  - Arquivos: `src/main/java/br/edu/impactreview/llm/OpenAiCompatibleLlmClient.java`, `src/main/java/br/edu/impactreview/llm/LlmConfig.java`
  - Testes: `OpenAiCompatibleLlmClientTest`
  - Evidência: sem chave, o teste não envia `Authorization`; com chave, envia `Bearer secret`; temperatura 0.1 e modelo vão no JSON
  - Observações: sem SDK proprietário. Defaults: `http://localhost:11434/v1`, `qwen2.5-coder:7b`, temperatura 0.1
- [x] Validar JSON com Jackson e remover Markdown fences
  - Status: CONCLUÍDO
  - Arquivos: `src/main/java/br/edu/impactreview/llm/LlmResponseParser.java`
  - Testes: `LlmResponseParserTest`
  - Evidência: 3 testes PASS, incluindo JSON cercado, lista vazia e JSON inválido
  - Observações: resposta inválida preserva o texto cru e devolve erro legível

## Fase 13 - Execução C1/C2

- [x] `ReviewService` executa diff, cia ou both em chamadas independentes
  - Status: CONCLUÍDO
  - Arquivos: `src/main/java/br/edu/impactreview/service/ReviewService.java`
  - Testes: `ExperimentalIsolationTest#livePipelineUsesIndependentCalls`, `ExperimentalIsolationTest#diffModeDoesNotCallTheSecondCondition`
  - Evidência: duas requisições POST; a primeira sem `CheckoutService`, a segunda com; system prompts iguais; modo diff faz uma única chamada
  - Observações: falha HTTP de uma condição não impede a tentativa da outra; o erro segue visível

## Fase 14 - Outputs e report.md

- [x] Gravar artefatos JSON e textos
  - Status: CONCLUÍDO
  - Arquivos: `src/main/java/br/edu/impactreview/output/ArtifactWriter.java`
  - Testes: `ExperimentalIsolationTest`
  - Evidência: dry-run gravou `diff.patch`, `changed-methods.json`, `call-graph.json`, `impacted-methods.json`, `impact-context.txt`, `prompt-c1.txt`, `prompt-c2.txt` e `report.md`
  - Observações: `raw` e `review` só aparecem quando o LLM é chamado
- [x] Gravar `report.md` sem declarar vencedor
  - Status: CONCLUÍDO
  - Arquivos: `src/main/java/br/edu/impactreview/output/ReportWriter.java`, `output/report.md`
  - Testes: `ExperimentalIsolationTest#dryRunKeepsCheckoutServiceOutOfC1`
  - Evidência: o relatório do demo contém `does not decide whether C2 is better than C1` e a relação `calculateOrderTotal() -> calculateFee()`
  - Observações: comparação científica fica fora do sistema

## Fase 15 - Cenário de demonstração

- [x] Criar template ecommerce com a versão BASE
  - Status: CONCLUÍDO
  - Arquivos: `samples/ecommerce-template/src/main/java/com/example/ShippingService.java`, `samples/ecommerce-template/src/main/java/com/example/CheckoutService.java`, `samples/ecommerce-template/src/main/java/com/example/Main.java`
  - Testes: `CallGraphBuilderTest`, `ExperimentalIsolationTest`
  - Evidência: `calculateFee` devolve reais; `calculateOrderTotal` soma o frete; o teste de grafo acha a chamada
  - Observações: layout `src/main/java` para o descobridor de source roots

## Fase 16 - Scripts de demonstração

- [x] Script PowerShell
  - Status: CONCLUÍDO
  - Arquivos: `scripts/create-demo-repo.ps1`
  - Testes: execução do script em 2026-11-02
  - Evidência: criou `demo-repo`, commit BASE `fedf54a9b96d971325ebd7d00497ae9296c94861`, commit HEAD `ad0ab944c4362ed92b8344d5a0802625a86f7070`, e imprimiu o comando do jar
  - Observações: identidade Git é só local, dentro de `demo-repo`
- [x] Script Bash
  - Status: CONCLUÍDO
  - Arquivos: `scripts/create-demo-repo.sh`
  - Testes: não executado neste Windows
  - Evidência: o arquivo replica os mesmos passos do PowerShell, que foi executado; `bash` disponível é o stub de WindowsApps e não foi usado
  - Observações: a execução real deste script fica para um ambiente com Bash

## Fase 17 - README

- [x] README com problema, hipótese, arquitetura, uso e limitações
  - Status: CONCLUÍDO
  - Arquivos: `README.md`
  - Testes: não aplicável
  - Evidência: o arquivo cobre os 20 tópicos pedidos, o Mermaid e o link para este checklist
  - Observações: documentação em português; prompts e relatório seguem o inglês do enunciado

## Fase 18 - Auditoria final

- [x] Auditar itens contra código e testes
  - Status: CONCLUÍDO
  - Arquivos: `IMPLEMENTATION_CHECKLIST.md`
  - Testes: suíte completa de 22 testes
  - Evidência: cada item acima cita arquivo existente e teste ou execução correspondente; ver resumo final
  - Observações: auditoria feita depois do `mvn clean package` final
- [x] Executar `mvn clean package`
  - Status: CONCLUÍDO
  - Arquivos: `target/impact-review.jar`
  - Testes: 22 testes executados na fase test do package
  - Evidência: BUILD SUCCESS em 2026-11-02 13:35, jar sombreado com `Main-Class` `br.edu.impactreview.Main`
  - Observações: o dry-run posterior ao jar anterior continua válido porque o código de produção não mudou depois dele; o jar foi regenerado em seguida

## Fase 2 futura - LLM-as-a-Judge

- [x] Documentar avaliação pointwise futura sem implementá-la
  - Status: CONCLUÍDO
  - Arquivos: `README.md`, `src/main/java/br/edu/impactreview/model/Oracle.java`
  - Testes: não aplicável
  - Evidência: README descreve `review-c1.json -> Pointwise Judge -> metrics-c1.json` e o equivalente de C2; `Oracle` não é referenciada por nenhuma chamada
  - Observações: não há cliente, prompt nem métrica de juiz

## Decisões e desvios

- Projeto criado em `impact-review/` porque o workspace estava vazio e o enunciado usa essa raiz.
- O JDK instalado é 21. O compilador emite bytecode 17.
- O demo usa `src/main/java/com/example` para o JavaParser achar o source root e para o identificador estável ter pacote.
- `--output` foi acrescentado, com padrão `output`.
- O patch salvo contém somente arquivos `.java`.
- Chamadas resolvidas para fora do projeto não entram no call graph.
- Construtores explícitos entram no índice. `new` não vira aresta.
- `impactedBy` guarda o método alterado que originou o impacto.
- `slf4j-api` foi forçado para 2.0.16. Sem isso, o JGit puxava a API 1.7 e os logs caíam num binder vazio.
- O script PowerShell grava `ShippingService` com newline final, para a chave da classe não aparecer como linha alterada.
- `Oracle` existe só como estrutura da fase futura.

## Pendências conhecidas

- Demonstração com um modelo real não foi feita neste computador. Ollama não está instalado e `http://127.0.0.1:11434` não respondeu em 2026-11-02. O cliente HTTP foi exercido por um servidor embutido nos testes.
- O script Bash não foi executado aqui.
- Métodos removidos por completo não são mapeados no HEAD.
- O identificador usa quantidade de parâmetros, então sobrecargas com a mesma aridade colidem.
- O call graph não cobre `ObjectCreationExpr`, lambdas como métodos próprios nem fluxo de dados.
- O grafo é montado com os arquivos em disco. A árvore de trabalho precisa corresponder ao HEAD.
- LLM-as-a-Judge, risk score, RAG, outras linguagens e integração com GitHub continuam fora do MVP.
- Fora do escopo, e não implementado: Spring Boot, Neo4j, MongoDB, PostgreSQL, Redis, frontend, dashboard, GitHub App, webhooks, autenticação, usuários, comentários automáticos no GitHub, mineração histórica, churn, frequência de bugs, co-change, embeddings, banco vetorial, fine-tuning, análise dinâmica, geração automática de testes, análise completa de data flow e comparação automática declarando um vencedor.

## Evidências de build e testes

### Execução - 2026-11-02 13:31

Comando:
`mvn clean test`

Resultado:
PASS

Resumo:
21 testes, 0 falhas, 0 erros. Esta execução é anterior ao teste de fallback heurístico.

### Execução - 2026-11-02 13:31

Comando:
`mvn clean package`

Resultado:
PASS

Resumo:
21 testes, 0 falhas, e `target/impact-review.jar` gerado. Substituída pela execução final abaixo.

### Execução - 2026-11-02 13:35

Comando:
`mvn clean package`

Resultado:
PASS

Resumo:
22 testes, 0 falhas, 0 erros. JAR sombreado em `target/impact-review.jar`. Tempo 6,9 s. Finished at 2026-11-02T13:35:18-03:00.

### Execução manual - 2026-11-02 13:33

Comando:
`powershell -ExecutionPolicy Bypass -File scripts/create-demo-repo.ps1`

Resultado:
PASS

Resumo:
BASE `fedf54a9b96d971325ebd7d00497ae9296c94861`. HEAD `ad0ab944c4362ed92b8344d5a0802625a86f7070`.

Comando:
`java -jar target/impact-review.jar review --repo demo-repo --base HEAD~1 --head HEAD --mode both --depth 1 --dry-run`

Resultado:
PASS

Resumo:
Método alterado `ShippingService#calculateFee(2)`. Impactado `CheckoutService#calculateOrderTotal(3)`. Aresta `RESOLVED`. `prompt-c1.txt` sem `CheckoutService`. `prompt-c2.txt` com `CheckoutService`. LLM não chamado.

## Resumo final de implementação

### Implementado

- CLI Java 17 com diff, detecção de métodos, call graph, impacto, contexto, prompts C1/C2, dry-run, cliente HTTP e relatório.
- Cenário ecommerce em que só `calculateFee` muda e `calculateOrderTotal` aparece apenas em C2.
- Testes de isolamento da variável experimental.
- Scripts de demo e README.

### Não implementado por escopo

- LLM-as-a-Judge e a classe `Oracle` ficam só documentados.
- Spring Boot, banco, Neo4j, frontend, GitHub App, RAG, risk score e comparação automática de vencedor.

### Limitações conhecidas

- Sem modelo local instalado, a chamada real ao qwen não foi reproduzida aqui. O protocolo HTTP foi.
- Grafo simples, sem data flow e sem tratamento perfeito de métodos apagados ou de sobrecarga com a mesma aridade.
- O script Bash não rodou neste Windows.

### Evidências finais

- `mvn clean test`: PASS em 2026-11-02 13:31, 21 testes, antes do teste heurístico
- `mvn clean package`: PASS em 2026-11-02 13:35, 22 testes, 0 falhas, jar gerado

### Critérios de aceite

- [x] Criar o repositório demo
- [x] Gerar commits BASE e HEAD
- [x] Executar ImpactReview
- [x] Visualizar `diff.patch`
- [x] Visualizar `ShippingService.calculateFee` como método alterado
- [x] Visualizar `CheckoutService.calculateOrderTotal` como impactado
- [x] Visualizar `calculateOrderTotal -> calculateFee`
- [x] Confirmar que `prompt-c1.txt` não contém `CheckoutService`
- [x] Confirmar que `prompt-c2.txt` contém `CheckoutService`
- [x] Executar C1 e C2 com o mesmo cliente, modelo, temperatura e system prompt, em chamadas independentes. Evidência automatizada com servidor HTTP compatível. Um modelo real não estava disponível nesta máquina.
- [x] Gerar `review-c1.json` no teste `ExperimentalIsolationTest#livePipelineUsesIndependentCalls`
- [x] Gerar `review-c2.json` no mesmo teste
- [x] Gerar `report.md`
- [x] `mvn clean test` sem falhas
- [x] `mvn clean package` sem falhas
- [x] Checklist coerente com o código e os testes
- [x] Nenhum item obrigatório marcado sem evidência
