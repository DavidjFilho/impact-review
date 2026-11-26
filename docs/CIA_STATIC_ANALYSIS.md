# ImpactReview: A Análise Estática de Impacto (CIA) Explicada

Este documento explica **o código da Change Impact Analysis (CIA)** do ImpactReview, ou seja, o componente que recebe um pull request e devolve, em texto, os métodos **fora do diff** que dependem do código alterado.

O foco é o papel do código no projeto. O CIA não é o produto final: ele é a **variável independente do experimento C1 vs C2** descrito em [PROJECT_GUIDE.md](PROJECT_GUIDE.md). Cada decisão de implementação abaixo é explicada em função desse objetivo.

> [!NOTE]
> Este documento complementa o [PROJECT_GUIDE.md](PROJECT_GUIDE.md) (metodologia, dataset, juiz e resultados) e o material de estudo *"ImpactReview e CHID: comparação integral"*, que compara o ImpactReview com o artigo de Göçmen et al. (2025). A Seção 2 resume essa comparação.

---

## Sumário

1. [O papel do CIA no projeto](#1-o-papel-do-cia-no-projeto)
2. [Relação com o CHID (Göçmen et al., 2025)](#2-relação-com-o-chid-göçmen-et-al-2025)
3. [Visão geral do pipeline](#3-visão-geral-do-pipeline)
4. [As etapas do CIA no código](#4-as-etapas-do-cia-no-código)
5. [Como o CIA chega ao LLM: isolamento experimental](#5-como-o-cia-chega-ao-llm-isolamento-experimental)
6. [Artefatos gerados](#6-artefatos-gerados)
7. [Limitações conhecidas e impacto na validade](#7-limitações-conhecidas-e-impacto-na-validade)
8. [Do código aos resultados](#8-do-código-aos-resultados)
9. [Mapa de testes](#9-mapa-de-testes)
10. [Glossário rápido](#10-glossário-rápido)

---

## 1. O papel do CIA no projeto

### 1.1 O problema que o CIA ataca

O ImpactReview investiga a **"miopia do diff"**: um revisor (humano ou LLM) que lê só o diff vê **o que mudou**, mas não vê **quem depende do que mudou**. Quando uma alteração muda o contrato de um método (escala, nulidade, fronteira, fuso horário, semântica de flag), quem quebra é o **chamador**, e ele normalmente está fora do diff.

A pergunta de pesquisa (RQ1) e a hipótese são:

> **RQ1:** *Como a inclusão de contexto estrutural influencia a qualidade das revisões de código realizadas por LLMs?*  
> **Hipótese:** *O contexto estrutural favorece especialmente a compreensão de impactos interprocedurais.*

### 1.2 O CIA como variável independente

O experimento compara duas condições com o mesmo modelo, a mesma temperatura e o mesmo *system prompt*:

| Condição | Entrada do LLM | Papel do CIA |
| :--- | :--- | :--- |
| **C1 (Diff-Only)** | Diff unificado | Ausente (linha de base) |
| **C2 (Diff + CIA)** | Diff unificado + bloco `STRUCTURAL IMPACT CONTEXT` | **É a única diferença entre as condições** |

Por isso o código do CIA tem três requisitos:

1. **Precisão:** os chamadores entregues precisam ser chamadores reais do método alterado. Um contexto errado pode atrapalhar C2 e confundir o resultado.
2. **Determinismo:** a mesma entrada deve gerar o mesmo contexto, para que a diferença entre C1 e C2 venha do LLM, não do CIA.
3. **Isolamento:** nada do CIA pode vazar para C1. O diff deve ser byte a byte idêntico nas duas condições.

### 1.3 O que o CIA entrega

A saída é **uma lista de métodos chamadores, com seu código-fonte**, serializada em texto. O CIA **não** calcula risco, **não** atribui pesos e **não** decide se a mudança está errada. Quem interpreta o contexto é o LLM revisor.

---

## 2. Relação com o CHID (Göçmen et al., 2025)

O ImpactReview **se inspira** no CHID (*Context-aware Hierarchical Impact Detection*), mas **não o reproduz**. A descrição que melhor representa essa relação é:

> O ImpactReview é inspirado na abordagem de análise de dependências baseada em grafos de chamadas proposta por Göçmen et al. (2025), em particular no mecanismo de identificação de métodos potencialmente afetados por mudanças em um pull request (Seção 3.2.3 do artigo). Diferentemente da ferramenta original, que combina análise estrutural e mineração de repositórios para auxiliar revisores humanos, esta implementação usa uma análise estática simplificada para recuperar o código-fonte dos métodos chamadores e entregá-lo como contexto adicional a um LLM revisor.

### 2.1 Mesma técnica, finalidades diferentes

```mermaid
flowchart LR
    subgraph CHID["CHID (artigo original)"]
        direction TB
        A1["Pull Request"] --> A2["Análise de dependências"]
        A1 --> A3["Mineração de histórico (MSR)"]
        A2 --> A4["Grafo de impacto + métricas + Risk Score"]
        A3 --> A4
        A4 --> A5["Revisor humano"]
    end
    subgraph IR["ImpactReview"]
        direction TB
        B1["Pull Request / Git diff"] --> B2["Análise de dependências"]
        B2 --> B3["Chamadores + código-fonte"]
        B3 --> B4["Texto no prompt"]
        B4 --> B5["LLM revisor"]
    end
```

| Aspecto | CHID | ImpactReview |
| :--- | :--- | :--- |
| Problema | Limitações informacionais do code review humano | Limitações de contexto da revisão por LLM |
| Técnica | CIA combinada com MSR | CIA baseada em grafo de chamadas |
| Revisor | Humano | LLM |
| Intervenção | Grafos, métricas de impacto e risco | Contexto estrutural adicional no prompt |
| Avaliação | Grupos focais e viabilidade computacional | Comparação C1 vs C2 com juiz ancorado em oráculo |
| Pergunta | CIA melhora a experiência de code review? | CIA melhora a qualidade das revisões feitas por LLMs? |

### 2.2 O que foi mantido, adaptado ou deixado de fora

| Categoria | Itens |
| :--- | :--- |
| **Princípios mantidos** | Análise estática de Java; ASTs com JavaParser; resolução de tipos (Symbol Solver); grafo de chamadas; identificação de chamadores potencialmente impactados; propagação limitada por profundidade. |
| **Implementações adaptadas** | Diff textual + mapeamento de linhas em vez de ChangeDistiller; grafo em memória em vez de Neo4j; reconstrução completa em vez de atualização incremental; BFS reversa com profundidade configurável (padrão 1, artigo usa até 3); limite global de 10 chamadores. |
| **Não implementado** | Mineração de histórico; code churn, bug frequency, co-change, author merge rate, PR size; PageRank e *Impact Size*; *Risk Score*; GitHub Bot e aplicação web. |
| **Introduzido pelo ImpactReview** | Recuperação do código-fonte dos chamadores; serialização do contexto em texto; enriquecimento do prompt de um LLM; comparação experimental Diff-only × Diff + CIA. |

> [!WARNING]
> **Não use o termo *Impact Size*** para descrever o ImpactReview. Essa é uma métrica do artigo (Eq. 5, baseada em PageRank) e não foi implementada. O ImpactReview só implementa uma versão de *Finding Potential Impact* (Seção 3.2.3).

### 2.3 Diferenças que importam para entender o código

- **Grafo em memória (`CallGraph`) em vez de Neo4j.** As relações são as mesmas (`(A)-[:CALLS]->(B)`), mas guardadas em `Map<MethodId, Set<MethodId>>` nos dois sentidos. Não há persistência.
- **Reconstrução a cada execução.** O CHID atualiza o grafo de forma incremental quando um PR é incorporado (Algoritmo 1, p. 14). O ImpactReview reanalisa o projeto inteiro em cada caso. Isso é mais caro, mas torna cada caso independente, que é o que um experimento precisa.
- **Detecção de métodos alterados por linhas, não por ASTs.** O CHID compara a AST antiga com a nova via ChangeDistiller (Algoritmo 2, p. 16). O ImpactReview pergunta *"qual declaração de método no HEAD contém as linhas alteradas pelo diff?"*. As perguntas são parecidas, mas não equivalentes: um método **removido por inteiro** não existe no HEAD e não é detectado (ver Seção 7).
- **Profundidade e limite.** O CHID busca vizinhos até o 3º grau, por legibilidade das visualizações. O ImpactReview usa `--depth 1` no experimento (só chamadores diretos) e um teto de 10 métodos, para manter o prompt de C2 pequeno e focado.

---

## 3. Visão geral do pipeline

O fluxo é orquestrado por [`ReviewService.execute`](../src/main/java/br/edu/impactreview/service/ReviewService.java). As caixas em azul formam o CIA propriamente dito.

```mermaid
flowchart TD
    CLI["ReviewCommand (CLI)<br/>--repo --base --head --mode --depth"] --> SVC["ReviewService"]

    SVC --> G1["GitRepository<br/>resolve base/head"]
    G1 --> G2["DiffExtractor<br/>diff unificado (só .java)"]
    G2 --> G3["DiffParser<br/>List of ChangedLine"]

    SVC --> P1["JavaProjectAnalyzer<br/>ASTs + Symbol Solver"]
    P1 --> P2["MethodIndex<br/>MethodId to MethodInfo"]

    G3 --> D1["ChangedMethodDetector<br/>linhas para métodos (AST do HEAD)"]
    P2 --> D1

    P1 --> C1["CallGraphBuilder<br/>MethodCallExpr para arestas"]
    C1 --> C2["CallGraph<br/>incoming / outgoing"]

    D1 --> I1["ImpactAnalyzer<br/>BFS reversa (depth, limit=10)"]
    C2 --> I1
    P2 --> I1

    I1 --> X1["ImpactContextExtractor<br/>STRUCTURAL IMPACT CONTEXT"]
    C2 --> X1

    G2 --> PR["ReviewPromptBuilder"]
    X1 --> PR
    PR --> PC1["prompt C1 = diff"]
    PR --> PC2["prompt C2 = diff + contexto"]

    classDef cia fill:#dbeafe,stroke:#1d4ed8,color:#111;
    class G3,P1,P2,D1,C1,C2,I1,X1 cia;
```

| Pacote | Classes | Responsabilidade |
| :--- | :--- | :--- |
| `git` | `GitRepository`, `DiffExtractor`, `DiffParser`, `ChangedLine`, `JavaDiff` | Obter o diff entre `base` e `head` e transformá-lo em intervalos de linhas. |
| `analysis` | `JavaProjectAnalyzer`, `ProjectModel`, `MethodIndex`, `MethodIdentifiers` | Parsear o projeto e indexar todas as declarações de métodos e construtores. |
| `analysis` | `ChangedMethodDetector` | Mapear linhas alteradas para métodos alterados. |
| `analysis` | `CallGraphBuilder`, `CallGraph` | Construir o grafo de chamadas do projeto. |
| `analysis` | `ImpactAnalyzer` | Calcular os chamadores impactados. |
| `analysis` | `ImpactContextExtractor` | Serializar o impacto em texto para o LLM. |
| `model` | `MethodId`, `MethodInfo`, `ChangedMethod`, `ImpactedMethod`, `CallEdge`, `ResolutionKind` | Tipos de dados imutáveis (records) compartilhados. |

---

## 4. As etapas do CIA no código

### 4.1 Extração do diff — `GitRepository` e `DiffExtractor`

**Arquivos:** [GitRepository.java](../src/main/java/br/edu/impactreview/git/GitRepository.java), [DiffExtractor.java](../src/main/java/br/edu/impactreview/git/DiffExtractor.java)

- `GitRepository` abre o repositório com **JGit**, resolve as refs `--base` e `--head` para commits e lê o conteúdo de um arquivo **na versão de um commit** (`readFile(commit, path)`), sem depender do disco.
- `DiffExtractor` gera o diff unificado entre as árvores dos dois commits, com detecção de renomeações, e **descarta arquivos que não são `.java`** (contados em `skippedNonJava`).

**Por que importa para o experimento:** esse mesmo texto (`JavaDiff.patch`) é usado em C1 e em C2. O CIA só **acrescenta** informação; nunca altera o diff.

> [!NOTE]
> No benchmark, [`scripts/run-review.sh`](../scripts/run-review.sh) aplica o patch sintético sobre o Joda-Time, cria um commit `HEAD: Mutation for PR-XX` e passa os hashes como `--base`/`--head`. Assim, cada PR sintético vira um intervalo Git real.

### 4.2 Linhas alteradas — `DiffParser`

**Arquivo:** [DiffParser.java](../src/main/java/br/edu/impactreview/git/DiffParser.java)

Transforma o diff em uma lista de `ChangedLine(filePath, startLine, endLine, kind)`, **sempre em coordenadas da versão nova (HEAD)**:

- **Adições (`+`)**: viram intervalos `ADDITION` nas linhas do HEAD. Intervalos contíguos do mesmo arquivo são mesclados.
- **Remoções puras (`-` sem `+` correspondente)**: não existem no HEAD, então viram uma **lacuna** `DELETION` entre a linha anterior e a seguinte (`[newLine-1, newLine]`). Isso indica *"algo foi removido aqui"*.
- Ignora arquivos removidos (`+++ /dev/null`), arquivos não Java e linhas de metadados (`index`, `rename`, `similarity`...).

Esse tratamento de remoções foi introduzido no commit `f58188c` (*fix(diff): mapear remoções puras em diffs para métodos modificados*). Antes, um PR que só **apagava** linhas (ex.: remover um `if (x == null) return ...;`, típico de `NULLABILITY_CONTRACT`) não gerava nenhum método alterado e, portanto, nenhum contexto para C2.

> [!IMPORTANT]
> Essa correção melhorou o mapeamento por linhas, mas **não** transforma o ImpactReview em um comparador de ASTs como o ChangeDistiller do CHID. A remoção de um método inteiro continua invisível (ver Seção 7).

### 4.3 Modelo do projeto — `JavaProjectAnalyzer` e `MethodIndex`

**Arquivos:** [JavaProjectAnalyzer.java](../src/main/java/br/edu/impactreview/analysis/JavaProjectAnalyzer.java), [MethodIndex.java](../src/main/java/br/edu/impactreview/analysis/MethodIndex.java), [ProjectModel.java](../src/main/java/br/edu/impactreview/analysis/ProjectModel.java)

1. Procura todos os diretórios `src/main/java` do repositório (ignorando `target`, `.git`, `output`, `.idea`). **Código de teste não entra no grafo.**
2. Configura o **JavaParser** (nível Java 17) com um `CombinedTypeSolver`:
   - um `JavaParserTypeSolver` por *source root* (resolve tipos do próprio projeto);
   - um `ReflectionTypeSolver` (resolve tipos do JDK).
3. Parseia os arquivos **em ordem alfabética de caminho**. Isso torna a ordem do índice, das arestas e, portanto, dos chamadores, determinística.
4. Registra cada `MethodDeclaration` e `ConstructorDeclaration` no `MethodIndex` como `MethodInfo` (id, arquivo, linhas, assinatura e **código-fonte completo, incluindo Javadoc**).

O `MethodIndex` tem duas visões:

- `byId`: busca exata por `MethodId`;
- `byNameAndArity` (`nome#aridade`): usada nos *fallbacks* de resolução.

No Joda-Time isso resulta em **3.837 métodos** indexados e **7.168 arestas** de chamada.

> [!NOTE]
> O `JavaProjectAnalyzer` lê os arquivos **do disco** (a *working tree*), enquanto o `ChangedMethodDetector` lê a versão do commit `head` via JGit. Por isso o `ReviewService` avisa quando a *working tree* não está limpa: o grafo pressupõe que o disco corresponde ao HEAD. O script de benchmark garante isso ao fazer *checkout* do commit da mutação.

### 4.4 Identidade de métodos — `MethodId` e `MethodIdentifiers`

**Arquivos:** [MethodId.java](../src/main/java/br/edu/impactreview/model/MethodId.java), [MethodIdentifiers.java](../src/main/java/br/edu/impactreview/analysis/MethodIdentifiers.java)

Todo o CIA depende de uma pergunta simples: *o método declarado aqui é o mesmo que é chamado ali?* A resposta é o `MethodId`:

```text
MethodId(typeName, methodName, parameterTypes)
stableId = "org.joda.time.DateTimeZone#forOffsetHoursMinutes(int,int)"
```

`MethodIdentifiers` produz esse id por **dois caminhos**, que precisam concordar:

| Caminho | Usado em | Fonte dos tipos |
| :--- | :--- | :--- |
| `from(CallableDeclaration)` | Declarações (índice, métodos alterados, chamador) | Resolve o tipo de cada parâmetro com o Symbol Solver; se falhar, qualifica pela AST (imports explícitos, tipos aninhados, `java.lang`, pacote atual). |
| `fromResolved(ResolvedMethodDeclaration)` | Alvo de uma chamada resolvida | Tipos do Symbol Solver. |

Regras de canonicalização para os dois lados gerarem o mesmo texto:

- genéricos são apagados (`List<String>` → `java.util.List`); variáveis de tipo viram seu *bound* ou `java.lang.Object`;
- varargs viram array (`String...` → `java.lang.String[]`);
- classes internas usam `.` em vez de `$`;
- métodos de classes anônimas recebem o nome `Anonymous<N>` no tipo envolvente, e corpos de constantes de enum recebem o nome da constante, para não colidirem com métodos da classe externa.

**Por que importa:** antes do commit `a313c89` (*fix(cia): distinguir sobrecargas Java por tipos canônicos de parâmetros*), o id usava só a **aridade** (`#standardPeriodIn(2)`). Sobrecargas com o mesmo número de parâmetros (ex.: `getInstance(DateTimeZone)` × `getInstance(Chronology)`) colapsavam em um só nó e o CIA podia entregar a C2 chamadores de **outra** sobrecarga. Isso é ruído no tratamento experimental.

> [!WARNING]
> Os artefatos do benchmark atual em `output/benchmark/PR-XX/` foram gerados **antes** dessa correção e mostram ids no formato antigo (`...#standardPeriodIn(2)`). Uma nova execução gera ids com tipos (`...#standardPeriodIn(org.joda.time.ReadablePeriod,long)`). Ao comparar execuções, considere essa diferença.

### 4.5 Métodos alterados — `ChangedMethodDetector`

**Arquivo:** [ChangedMethodDetector.java](../src/main/java/br/edu/impactreview/analysis/ChangedMethodDetector.java)

Para cada `ChangedLine`:

1. Lê o arquivo **na versão `head`** via JGit e o parseia com o parser configurado.
2. Seleciona os métodos e construtores cujo intervalo de linhas **intersecta** a alteração:
   - `ADDITION`: qualquer sobreposição entre o intervalo alterado e o do método;
   - `DELETION`: a lacuna inteira precisa estar **dentro** do método. Assim, apagar um campo ou um método inteiro entre dois métodos vizinhos não é atribuído por engano a nenhum deles.
3. Se houver declarações aninhadas (ex.: método de classe anônima dentro de outro método), mantém **só a mais interna**.
4. Deduplica por `MethodId` e devolve `ChangedMethod` (id, arquivo, linhas, assinatura, fonte).

Linhas que não caem em nenhum método (imports, campos, Javadoc de classe) geram um aviso e são ignoradas. Para o dataset, isso não é problema: cada caso altera **exatamente um método**.

Esses métodos são as **sementes** da propagação.

### 4.6 Grafo de chamadas — `CallGraphBuilder` e `CallGraph`

**Arquivos:** [CallGraphBuilder.java](../src/main/java/br/edu/impactreview/analysis/CallGraphBuilder.java), [CallGraph.java](../src/main/java/br/edu/impactreview/analysis/CallGraph.java)

O `CallGraph` guarda três estruturas:

```java
Map<MethodId, Set<MethodId>> outgoing; // chamador -> chamados
Map<MethodId, Set<MethodId>> incoming; // chamado  -> chamadores  (usado pela CIA)
List<CallEdge> edges;                  // lista serializável (caller, callee, resolution)
```

Arestas duplicadas são descartadas, e `LinkedHashSet`/`LinkedHashMap` preservam a ordem de inserção (determinismo).

O `CallGraphBuilder` percorre cada método e construtor do projeto e, para cada `MethodCallExpr` **pertencente diretamente a ele** (`ownedBy`: chamadas dentro de lambdas contam para o método envolvente; chamadas dentro de métodos de classes anônimas contam para o método anônimo), tenta criar uma aresta:

```mermaid
flowchart TD
    A["MethodCallExpr"] --> B{"call.resolve()<br/>(Symbol Solver)"}
    B -- "ok" --> C{"MethodId resolvido<br/>existe no índice?"}
    C -- "sim" --> R1["Aresta RESOLVED"]
    C -- "não" --> D{"Mesmo tipo + nome + aridade:<br/>1 candidato?"}
    D -- "sim" --> R1
    D -- "vários" --> E{"Tipos simples dos<br/>parâmetros batem em 1?"}
    E -- "sim" --> R1
    E -- "não" --> X1["Sem aresta (log)"]
    D -- "nenhum" --> X2["Fora do projeto (JDK, libs):<br/>ignorada"]
    B -- "exceção" --> F{"Nome + aridade no projeto<br/>inteiro: 1 candidato?"}
    F -- "sim" --> R2["Aresta HEURISTIC"]
    F -- "vários" --> X3["Ambígua: sem aresta"]
    F -- "nenhum" --> X4["Não resolvida: sem aresta"]
```

Pontos de projeto:

- **Preferência por precisão:** quando há ambiguidade, o builder **não cria aresta**. Uma aresta falsa colocaria no prompt de C2 um chamador que não tem relação com a mudança.
- **Chamadas resolvidas para fora do projeto** (ex.: `String.equals`) nunca recebem *fallback* heurístico. Isso evita ligar uma chamada ao JDK a um método do projeto com o mesmo nome.
- **`ResolutionKind`** registra a origem de cada aresta (`RESOLVED` ou `HEURISTIC`) em `call-graph.json`, o que permite auditar quanto do grafo depende de heurística. No PR-01 do benchmark, 15 das 7.168 arestas são heurísticas.

### 4.7 Propagação do impacto — `ImpactAnalyzer`

**Arquivo:** [ImpactAnalyzer.java](../src/main/java/br/edu/impactreview/analysis/ImpactAnalyzer.java)

Implementa *Finding Potential Impact* como uma **busca em largura (BFS) reversa** sobre `incoming`:

```text
visited ← métodos alterados
fila    ← (método alterado, raiz = ele mesmo, profundidade 0)
enquanto fila não vazia e |impactados| < limit:
    (m, raiz, d) ← fila.removeFirst()
    para cada chamador c em callersOf(m):
        se c já visitado: continue
        se d+1 < depth: fila.add(c, raiz, d+1)
        se c é método alterado: continue      # já está no diff
        impactados.add(c, profundidade d+1, impactedBy = raiz)
        se |impactados| == limit: pare
```

| Parâmetro | Valor | Origem |
| :--- | :--- | :--- |
| `depth` | `1` no experimento (só chamadores diretos) | `--depth` da CLI; precisa ser ≥ 1 |
| `limit` | `10` (`DEFAULT_LIMIT`) | Constante; não exposta na CLI |

Propriedades relevantes para o experimento:

- **Só chamadores fora do diff.** Um chamador que também foi alterado já está no diff e não é repetido no contexto. Ele ainda é usado como ponte para níveis mais profundos.
- **Ciclos e recursão** são visitados uma única vez (`visited`).
- **Atribuição à raiz:** cada impactado guarda `impactedBy`, o método alterado que originou o caminho. Com várias sementes, o chamador fica com a primeira que o alcançou.
- **Limite global e ordem determinística:** os chamadores são consumidos na ordem de inserção do grafo, que segue a ordem alfabética dos arquivos. Ao atingir 10, o restante é descartado (com um aviso no log). O limite mantém o prompt de C2 enxuto.

**Por que `depth = 1`:** o experimento principal (`n = 50`, Defects4J) seleciona casos com ao menos um **chamador direto** fora do diff. Aumentar a profundidade traria métodos mais distantes na cadeia de chamadas, com risco de diluir o sinal no prompt e de estourar o limite de 10 antes dos chamadores mais relevantes.

### 4.8 Serialização para o LLM — `ImpactContextExtractor`

**Arquivo:** [ImpactContextExtractor.java](../src/main/java/br/edu/impactreview/analysis/ImpactContextExtractor.java)

Esta etapa não existe no CHID: é o que transforma a CIA em **contexto consumível por um LLM**. Para cada método alterado, o extrator escreve os chamadores impactados com:

- **File**: caminho do arquivo do chamador;
- **Method**: `stableId` do chamador;
- **Relationship**: arestas `X.m() CALLS Y.n()` entre o chamador e o método alterado (ou outro método alterado/impactado). Sem aresta direta, escreve *"is within the impact depth of ..."*;
- **Depth**: distância até o método alterado;
- **Source**: código-fonte **só do método chamador** (com Javadoc), não do arquivo inteiro.

Exemplo real (PR-01, artefato `impact-context.txt`, formato de id anterior ao commit `a313c89`):

```text
STRUCTURAL IMPACT CONTEXT

Changed method:
org.joda.time.base.BaseSingleFieldPeriod#standardPeriodIn(2)

Impacted caller outside the diff:

File:
src/main/java/org/joda/time/Hours.java

Method:
org.joda.time.Hours#standardHoursIn(1)

Relationship:
Hours.standardHoursIn()
CALLS
BaseSingleFieldPeriod.standardPeriodIn()

Depth:
1

Source:
/** ... Javadoc com o contrato: "One day consists of 24 hours" ... */
public static Hours standardHoursIn(ReadablePeriod period) {
    int amount = BaseSingleFieldPeriod.standardPeriodIn(period, DateTimeConstants.MILLIS_PER_HOUR);
    return Hours.hours(amount);
}
```

Duas escolhas de projeto se destacam:

- **Incluir o código e o Javadoc do chamador**, não só o nome. O Javadoc costuma declarar o contrato que a mutação quebra (unidades, tratamento de `null`, inclusividade). Sem ele, o LLM saberia **quem** chama, mas não **o que** o chamador espera.
- **Recortar só o método**, para manter o prompt pequeno. No benchmark, o prompt de C2 tem cerca de 2.615 tokens, contra cerca de 799 em C1.

Quando nenhum método é mapeado, ou não há chamadores, o bloco ainda aparece com uma frase explícita (*"No changed methods were mapped..."* / *"No impacted callers outside the diff..."*). Assim, C2 tem sempre o mesmo formato.

---

## 5. Como o CIA chega ao LLM: isolamento experimental

**Arquivos:** [ReviewPromptBuilder.java](../src/main/java/br/edu/impactreview/prompt/ReviewPromptBuilder.java), [ReviewService.java](../src/main/java/br/edu/impactreview/service/ReviewService.java), [ReviewMode.java](../src/main/java/br/edu/impactreview/model/ReviewMode.java)

```text
C1:  PULL REQUEST DIFF\n\n<diff>\n\nReview the change and identify concrete problems.
C2:  PULL REQUEST DIFF\n\n<diff>\n\n<STRUCTURAL IMPACT CONTEXT>\n\nReview the change and identify concrete problems.
```

Garantias implementadas no código:

| Garantia | Como é obtida |
| :--- | :--- |
| Mesmo *system prompt* | `ReviewPromptBuilder.SYSTEM_PROMPT` é uma constante usada nas duas chamadas. |
| Mesmo diff | O mesmo `javaDiff.patch()` alimenta `buildC1` e `buildC2`. |
| Única diferença = contexto CIA | `buildC2` só insere `impactContext` entre o diff e a instrução final. |
| Chamadas independentes | C1 e C2 são duas requisições HTTP separadas, sem histórico compartilhado. |
| Mesma análise para as duas condições | O CIA é calculado **uma vez** por execução, antes de montar os prompts. |
| Inspeção sem custo | `--dry-run` executa todo o CIA e grava os prompts sem chamar o LLM. |

O *system prompt* foi escrito para que C2 **aproveite** o contexto sem favorecer C2 de forma injusta. As instruções valem para as duas condições, e o passo 3 é condicional:

> *"When structural impact context is provided, read each supplied caller and decide whether it still behaves correctly with the new behavior of the changed method. Name the caller in `related_method` when it is affected."*

O passo 2 (*"a value can keep a compatible type while changing its scale, unit, range, sign or nullability"*) corresponde às cinco categorias de mutação do dataset e também vale para C1.

O teste [ExperimentalIsolationTest.java](../src/test/java/br/edu/impactreview/service/ExperimentalIsolationTest.java) verifica essas garantias: o chamador (`CheckoutService.calculateOrderTotal`) aparece em `prompt-c2.txt` e **não** aparece em `prompt-c1.txt` nem em `diff.patch`.

---

## 6. Artefatos gerados

Gravados por [ArtifactWriter.java](../src/main/java/br/edu/impactreview/output/ArtifactWriter.java) no diretório `--output` (no benchmark, `output/benchmark/PR-XX/`):

| Arquivo | Conteúdo | Uso |
| :--- | :--- | :--- |
| `diff.patch` | Diff unificado (só Java) | Entrada comum de C1 e C2 |
| `changed-methods.json` | Métodos alterados (id, arquivo, linhas, assinatura, fonte) | Conferir se o método causador do oráculo foi detectado |
| `call-graph.json` | `methodsAnalyzed`, `edgeCount` e todas as arestas com `resolution` | Auditar o grafo e as arestas heurísticas |
| `impacted-methods.json` | Chamadores impactados (id, profundidade, `impactedBy`, fonte) | Conferir se o chamador do oráculo foi recuperado |
| `impact-context.txt` | Bloco `STRUCTURAL IMPACT CONTEXT` | Exatamente o que C2 recebe a mais |
| `prompt-c1.txt` / `prompt-c2.txt` | Prompts completos | Reprodutibilidade |
| `review-c1.json` / `review-c2.json`, `raw-*.txt` | Respostas do LLM (parseadas e brutas) | Entrada do LLM-as-a-Judge |
| `report.md` | Resumo legível da execução | Inspeção manual |

> [!TIP]
> Para validar a **cobertura do CIA** em um caso, compare `impacted-methods.json` com o campo do chamador impactado no `oracle.json`. Se o chamador do oráculo não aparece, C2 não recebeu a informação decisiva, e uma derrota ou empate de C2 nesse caso deve ser lida como falha de recuperação, não do LLM.

---

## 7. Limitações conhecidas e impacto na validade

As limitações abaixo vêm diretamente do código. Para cada uma, indicamos o efeito esperado no experimento.

| Limitação | Origem no código | Efeito no experimento |
| :--- | :--- | :--- |
| **Só `MethodCallExpr` gera arestas.** `new X(...)` (`ObjectCreationExpr`), `this(...)`/`super(...)` e referências de método (`X::m`) não são considerados. | `CallGraphBuilder.build` | Construtores alterados não têm chamadores; alterações alcançadas só via `new` ou `Foo::bar` não geram contexto. Construtores ainda aparecem como **chamadores**. |
| **Sem análise de polimorfismo** (CHA/RTA). A chamada é ligada ao método do tipo **estático** do receptor. | `call.resolve()` | Se o PR altera uma implementação concreta (ex.: `AbstractInterval.contains(long)`), chamadores que usam a interface ou a superclasse podem não ser ligados. Isso **subestima** o impacto. |
| **Remoção de método inteiro não é detectada.** | `ChangedMethodDetector` consulta só a AST do HEAD | Fora do escopo do dataset (assinaturas são preservadas), mas relevante para PRs reais. |
| **Limite fixo de 10 chamadores**, sem priorização. | `ImpactAnalyzer.DEFAULT_LIMIT` | Em métodos muito chamados, o chamador do oráculo pode ficar de fora por ordem alfabética de arquivo. |
| **Só `src/main/java`.** | `JavaProjectAnalyzer.isMainJava` | Testes não aparecem como chamadores. É intencional: o foco são os contratos de produção. |
| **Código fora de métodos é ignorado** (inicializadores de campo, blocos `static`). | `CallGraphBuilder` só percorre `CallableDeclaration` | Chamadas feitas nesses pontos não geram arestas. |
| **Grafo calculado sobre o HEAD.** | `JavaProjectAnalyzer` lê o disco | O grafo reflete a versão com a mudança. Como as mutações preservam assinaturas, os chamadores são os mesmos da base. |
| **Reconstrução completa a cada caso.** | `ReviewService` | Todo o projeto é reparseado em cada caso (ex.: 3.837 métodos no Joda-Time). Aceitável para o experimento offline (`n = 50`), mas não para uso contínuo em larga escala como o do CHID. |
| **Formato de `related_method`.** O *system prompt* pede `Class#method(parameterCount)`, enquanto o `stableId` atual usa tipos. | `ReviewPromptBuilder.SYSTEM_PROMPT` | Puramente cosmético para o juiz, que avalia o texto. Vale alinhar se `related_method` for usado em métricas automáticas. |

> [!IMPORTANT]
> Todas essas limitações tendem a **reduzir** a informação entregue a C2, nunca a dar a C2 informação que não existe no código. Portanto, elas jogam **contra** a hipótese: o ganho observado em C2 é uma estimativa conservadora do que um CIA mais completo poderia oferecer.

---

## 8. Do código aos resultados

As escolhas acima ajudam a interpretar o padrão de resultados reportados pelo juiz no experimento principal com **50 defeitos reais do Defects4J** ([DEFECTS4J_RESULTS.md](DEFECTS4J_RESULTS.md) e [PROJECT_GUIDE.md §7.6](PROJECT_GUIDE.md#76-resultados-empíricos-da-fase-2--experimento-principal-com-defects4j-n--50)):

- **Consciência interprocedural (métrica primária): 0,60 → 1,58 (+0,98; Wilcoxon p < 0,001).** É a dimensão que depende diretamente do que o `ImpactContextExtractor` entrega: identificadores, relações `CALLS` e código-fonte dos chamadores diretos (`depth = 1`, até 10 métodos). Em casos como [`Time-23`](examples/Time/Time-23/CASE_STUDY.md), recuperar `forTimeZone(...)` permite que C2 relacione o defeito ao contexto de utilização (`7/10 → 10/10`).
- **Detecção do defeito: praticamente inalterada (1,88 → 1,92; Δ = +0,04).** O CIA não altera o diff, e o revisor (`gpt-oss:120b`) já identifica a maioria das regressões locais apenas a partir do diff.
- **Grounding / Não-alucinação: 1,76 → 1,92 (+0,16).** Entregar apenas o código real dos métodos chamadores (em vez de arquivos inteiros) manteve o contexto focado sem elevar alucinações reportadas.
- **Cautela na leitura das notas:** C2 obteve maior nota total em **39 de 50 casos (78%)** (`7,96 → 9,30`, $\Delta = +1,34$). Contudo, o oráculo inclui os chamadores extraídos pelo próprio CIA (dependência parcial), o juiz não é cego à condição `C1/C2` e pode premiar explicações tecnicamente incorretas — como evidenciado na auditoria de [`Csv-3`](examples/Csv/Csv-3/CASE_STUDY.md). Os resultados devem, portanto, ser lidos junto às ameaças à validade em [PROJECT_GUIDE.md §8](PROJECT_GUIDE.md#8-ameaças-à-validade-threats-to-validity).

*(No estudo piloto anterior com 20 mutações sintéticas no Joda-Time, observou-se padrão qualitativamente semelhante na consciência interprocedural: `0,95 → 1,35`, $\Delta = +0,40$, `p = 0,028`, com efeito teto em detecção e acionabilidade.)*

---

## 9. Mapa de testes

| Teste | O que garante |
| :--- | :--- |
| [DiffParserTest](../src/test/java/br/edu/impactreview/git/DiffParserTest.java) | Adições, intervalos separados por contexto, remoções puras como lacuna, hunks mistos e patches de remoção do Defects4J. |
| [ChangedMethodDetectorTest](../src/test/java/br/edu/impactreview/analysis/ChangedMethodDetectorTest.java) | Interseção linha × método, sobrecargas de mesma aridade, método mais interno, remoções em fronteiras sem "vazar" para vizinhos, métodos ou campos apagados não atribuídos a vizinhos. |
| [MethodIdentifiersTest](../src/test/java/br/edu/impactreview/analysis/MethodIdentifiersTest.java) | Ids idênticos pela AST e pelo Symbol Solver em várias formas de tipo; classes anônimas separadas; *fallback* quando tipos não resolvem. |
| [CallGraphBuilderTest](../src/test/java/br/edu/impactreview/analysis/CallGraphBuilderTest.java) | Aresta básica, *fallback* heurístico único, distinção de sobrecargas, nenhuma aresta para chamadas ambíguas, nenhuma ligação de chamadas ao JDK. |
| [ImpactAnalyzerTest](../src/test/java/br/edu/impactreview/analysis/ImpactAnalyzerTest.java) | Chamador direto, chamador alterado não repetido, profundidade 2, ciclos, limite. |
| [ImpactContextExtractorTest](../src/test/java/br/edu/impactreview/analysis/ImpactContextExtractorTest.java) | Contexto contém só o método chamador, não o arquivo inteiro. |
| [ExperimentalIsolationTest](../src/test/java/br/edu/impactreview/service/ExperimentalIsolationTest.java) | Nada do CIA vaza para C1; chamadas independentes ao LLM; `--mode diff` não executa C2. |

```bash
mvn test                                       # testes unitários e de isolamento
./scripts/run-review.sh -i PR-01 --dry-run     # CIA completo em um caso, sem chamar o LLM
```

---
