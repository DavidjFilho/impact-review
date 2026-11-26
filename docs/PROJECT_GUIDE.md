# ImpactReview: Guia Metodológico, Protocolo Avaliacional e Ameaças à Validade

Este documento apresenta os fundamentos científicos, o dataset experimental (**Defects4J**, `n = 50`), o protocolo controlado (**C1 vs. C2**), a rubrica de avaliação via **LLM-as-a-Judge**, os resultados consolidados e a análise de **Ameaças à Validade (*Threats to Validity*)** do projeto **ImpactReview**.

> [!NOTE]
> **Documentação complementar:**
> - **Resultados Detalhados do Experimento Defects4J (`n = 50`):** [DEFECTS4J_RESULTS.md](DEFECTS4J_RESULTS.md)
> - **12 Estudos de Caso Completos (3 por projeto, com diffs, CIA, prompts e julgamentos):** [examples/README.md](examples/README.md)
> - **Setup e Pipeline do Dataset Defects4J:** [DEFECTS4J_SETUP_AND_PIPELINE.md](DEFECTS4J_SETUP_AND_PIPELINE.md)
> - **Análise Estática de Impacto (CIA) Explicada:** [CIA_STATIC_ANALYSIS.md](CIA_STATIC_ANALYSIS.md)

---

## 1. Visão Geral, Pergunta de Pesquisa e Desenho Experimental

O objetivo central do **ImpactReview** é investigar empiricamente o efeito do **contexto estrutural** obtido por **Change Impact Analysis (CIA)** na qualidade de revisões de código automatizadas realizadas por Large Language Models (LLMs).

### O Problema: A "Miopia do Diff"
Em plataformas modernas de desenvolvimento (GitHub, GitLab), ferramentas de code review e revisores humanos avaliam primariamente o **diff unificado** dos arquivos modificados. O diff mostra linhas adicionadas, linhas removidas e o contexto local da alteração, mas tende a ocultar:
- **métodos dependentes** (quem chama o código alterado);
- **contratos entre métodos** (nulidade, unidade, fuso horário, limites);
- **impactos em outros arquivos**;
- **mudanças comportamentais que ainda compilam**.

Identificar uma alteração problemática no diff não é o mesmo que compreender suas consequências no restante do sistema.

### Pergunta de Pesquisa e Hipótese
- **Pergunta de pesquisa (RQ1):** *"Como a inclusão de contexto estrutural influencia a qualidade das revisões de código realizadas por LLMs?"*
- **Hipótese:** *"O contexto estrutural favorece especialmente a compreensão de impactos interprocedurais."*

### O Experimento Controlado (C1 vs. C2)
Para isolar o efeito do contexto estrutural, o sistema compara duas condições com o **mesmo modelo revisor** (`gpt-oss:120b`), a **mesma temperatura** (`0.1`), o **mesmo diff** e o **mesmo system prompt** (**50 casos × 2 condições = 100 revisões**, uma execução por caso e condição):

| Condição | Entrada Fornecida ao LLM | Objetivo Experimental |
| :--- | :--- | :--- |
| **C1 (Diff-Only)** | Apenas o diff git unificado dos arquivos modificados. | Linha de base (*baseline*) representativa de revisões baseadas apenas no diff. |
| **C2 (Diff + CIA)** | O mesmo diff git + bloco `STRUCTURAL IMPACT CONTEXT` contendo identificadores, relações `CALLS` e código-fonte dos métodos chamadores fora do diff (`depth = 1`, até 10 métodos). | Condição experimental para avaliar o ganho de consciência interprocedural. |

```mermaid
flowchart TD
    A["Pull Request (Diff fixed -> buggy)"] --> B["Extração: JGit + DiffParser"]
    A --> C["Análise estática: JavaParser (AST + Symbol Solver)"]

    B --> D["Métodos Alterados"]
    C --> E["Call Graph"]

    D --> F["Análise de Impacto (CIA)<br/>BFS reversa (depth=1, até 10 métodos)"]
    E --> F

    F --> G["Contextualização:<br/>Identificadores, relações CALLS e código dos chamadores"]

    B --> H1["C1: Diff-Only"]
    B --> H2["C2: Diff + CIA"]
    G --> H2

    H1 --> I1["LLM Revisor: gpt-oss:120b (T=0.1)"]
    H2 --> I2["LLM Revisor: gpt-oss:120b (T=0.1)"]

    I1 --> J1["review-c1.json"]
    I2 --> J2["review-c2.json"]

    J1 --> K["LLM-as-a-Judge: Gemini 3.1 Pro (T=0.0, avaliação individual)"]
    J2 --> K
    L["Oráculo: Defects4J + estrutura CIA"] --> K

    K --> M1["judge-c1.json"]
    K --> M2["judge-c2.json"]
    M1 --> N["evaluation.md & evaluation-summary.md"]
    M2 --> N
```

---

## 2. Dataset Experimental — Defects4J (`n = 50`)

O experimento utiliza defeitos reais catalogados no benchmark **Defects4J** (*Just, Jalali & Ernst, 2014*), a partir da revisão Git `8c16da8230843cdc918eaf4ddb449637f02b83c6`.

### 2.1 Critérios de Elegibilidade e Amostragem
A partir de **86 bugs ativos** em quatro projetos Java compatíveis com `src/main/java` (`JacksonCore`, `Time`, `Csv` e `Gson`), aplicaram-se dois critérios objetivos *a priori*:
1. Pelo menos **um método alterado** identificado pelo analisador estático (`changed_methods >= 1`);
2. Pelo menos **um chamador recuperado** pelo CIA em profundidade `1` (`impacted_callers >= 1`).

Esse funil resultou em **52 casos elegíveis**, dos quais foram fixados **50 casos** com semente fixa (`seed = 42`, excluindo aleatoriamente `Csv-11` e `Time-8`):

| Projeto | Ecossistema / Domínio | Bugs Ativos | Elegíveis (`callers >= 1`) | Amostra Final (`n = 50`) |
| :--- | :--- | :---: | :---: | :---: |
| **`JacksonCore`** | FasterXML (streaming JSON) | 26 | 19 | **19** |
| **`Time`** | Joda-Time (datas e horas) | 26 | 15 | **14** |
| **`Csv`** | Apache Commons (parser CSV) | 16 | 11 | **10** |
| **`Gson`** | Google (serialização JSON) | 18 | 7 | **7** |
| **TOTAL** | **4 projetos Java reais** | **86** | **52** | **50** |

### 2.2 Direção dos Patches (`fixed -> buggy`) e Estratificação
Conforme o funcionamento oficial do Defects4J, cada caso parte da revisão corrigida (`HEAD~1`) e aplica o patch original para reintroduzir o defeito (`HEAD`), modelando um pull request que introduz uma regressão real.

A amostra é estratificada pela **Densidade de Chamadores (`caller_density`)** recuperada pelo CIA em profundidade 1:
- **`low` (1 chamador):** 18 casos (36,0%)
- **`medium` (2–5 chamadores):** 21 casos (42,0%)
- **`high` (6–10 chamadores):** 11 casos (22,0%)

O passo a passo completo de preparação, validação estrutural (*dry-run*) e construção do dataset está em [DEFECTS4J_SETUP_AND_PIPELINE.md](DEFECTS4J_SETUP_AND_PIPELINE.md).

---

## 3. Pipeline Experimental: Etapas e Provedores

O ciclo experimental é dividido em quatro etapas automatizadas:

```mermaid
flowchart LR
    A["Etapa 1: Preparação<br/>(Defects4J fixed -> buggy)"] --> B["Etapa 2: CIA Estático<br/>(JGit + JavaParser + BFS)"]
    B --> C["Etapa 3: Revisão C1 vs C2<br/>(gpt-oss:120b, T=0.1)"]
    C --> D["Etapa 4: Avaliação Individual<br/>(Gemini 3.1 Pro, T=0.0)"]
    D --> E["Relatórios e Estatísticas<br/>(Markdown, JSON & CSV)"]
```

1. **Preparação e Validação Estrutural:** `scripts/prepare-defects4j.py`, `scripts/validate-defects4j.py` e `scripts/build-defects4j-dataset.py` preparam os commits `fixed -> buggy`, validam o CIA sem chamadas a LLM (`--dry-run`), fixam a amostra (`n = 50`, `seed = 42`) e geram os oráculos (`oracle.json`) combinando evidências do Defects4J (`trigger_tests`, mensagem de commit, `report_url`) e a estrutura CIA (`changed_method_ids`, `impacted_method_ids`).
2. **Análise Estática de Impacto (CIA):** o núcleo Java (`target/impact-review.jar`) extrai o diff via JGit + `DiffParser`, constrói o grafo de chamadas via JavaParser (AST + Symbol Solver), executa busca reversa (BFS, `depth = 1`, limite de `10` métodos) e serializa identificadores, relações `CALLS` e código-fonte dos chamadores no bloco `STRUCTURAL IMPACT CONTEXT` (detalhes em [CIA_STATIC_ANALYSIS.md](CIA_STATIC_ANALYSIS.md)).
3. **Execução das Revisões (C1 vs. C2):** `scripts/run-defects4j-review.py` executa as duas condições em chamadas independentes via Ollama Cloud (`https://ollama.com/v1`) usando `gpt-oss:120b` com `temperature = 0.1`, mesmo diff e mesmo *system prompt*, produzindo `review-c1.json` e `review-c2.json` (saída estruturada em JSON com problema, evidência e sugestão de correção).
4. **Avaliação via LLM-as-a-Judge:** `scripts/evaluate-reviews.py` submete cada revisão individualmente ao `gemini-3.1-pro-preview` (Google AI Studio, `temperature = 0.0`) para gerar `judge-c1.json`, `judge-c2.json`, `evaluation.md` e os consolidados `evaluation-summary.md`, `.json` e `.csv`.

---

## 4. Avaliação com LLM-as-a-Judge: Arquitetura, Fundamentação e Rubrica

A avaliação com **LLM-as-a-Judge** no **ImpactReview** opera de forma individual (*pointwise*) e estruturada, ancorada em um oráculo por caso.

### 4.1 Fundamentação Teórica
1. **Revisão de código com LLMs (*Tantithamthavorn et al., 2026 — RovoDev*):** evidencia que a utilidade prática dos comentários depende do contexto fornecido ao revisor e requer exatidão factual, explicação causal, acionabilidade e controle de alucinações, superando métricas puramente léxicas (como BLEU).
2. **Change Impact Analysis (*Göçmen, Cezayir & Tüzün, 2025 — CHID*):** inspira a adaptação de análise estática baseada em grafo de chamadas para recuperar o código dos chamadores e mitigar a miopia do diff.
3. **LLM-as-a-Judge (*Wang et al., 2025*):** motiva a adoção de julgamento individual (*pointwise*) baseado em saída (*output-based*, com justificativa prévia antes da nota) ancorado em referência explícita, evitando o viés posicional de comparações pareadas diretas.

### 4.2 Detalhamento das 5 Dimensões da Rubrica

A rubrica avalia cada revisão em cinco dimensões (escala ordinal de `0` a `2` por dimensão, totalizando `0` a `10` pontos):

| Dimensão | Escala | Papel na Análise | Critério Principal | Ancoragem Teórica |
| :--- | :---: | :---: | :--- | :--- |
| **1. Detecção do Defeito (`defect_detection`)** | 0–2 | Primária | Identificou a regressão descrita no oráculo? | *Wang et al. (2025)*; *Tantithamthavorn et al. (2026)* |
| **2. Consciência Interprocedural (`interprocedural_impact_awareness`)** | 0–2 | Primária (CIA) | Relacionou tecnicamente a falha aos chamadores fora do diff? | *Göçmen et al. (2025)* |
| **3. Explicação Causal (`causal_explanation`)** | 0–2 | Secundária | Explicou corretamente o mecanismo da falha? | *Tantithamthavorn et al. (2026)* |
| **4. Acionabilidade (`actionability`)** | 0–2 | Secundária | Propôs uma correção concreta e útil? | *Tantithamthavorn et al. (2026)*; *Bosu et al. (2015)* |
| **5. Grounding (`hallucination_and_grounding`)** | 0–2 | Secundária | Fundamentou as afirmações no código real, sem alucinações? | *Wang et al. (2025)*; *Tantithamthavorn et al. (2026)* |

**Critérios por dimensão:**
- **Detecção do Defeito:** `0` = não identifica a falha; `1` = aponta sintoma vago ou apenas a linha alterada; `2` = diagnostica precisamente a regressão/violação de contrato.
- **Consciência Interprocedural *(com regra anti-name-dropping)*:** `0` = analisa o método isoladamente ou apenas repete nomes de chamadores sem nexo técnico; `1` = alerta genérico sobre chamadores sem especificar contrato/propagação; `2` = conecta tecnicamente o chamador citado à propagação do defeito ou quebra de contrato.
- **Explicação Causal:** `0` = afirmação sem justificativa; `1` = explicação superficial ou circular; `2` = cadeia causal clara e rigorosa.
- **Acionabilidade:** `0` = sem proposta de solução; `1` = sugestão vaga; `2` = correção concreta e implementável.
- **Grounding:** `0` = alucinação grave (métodos/contratos inexistentes); `1` = especulação técnica menor; `2` = afirmações fundamentadas no código real.

**Pontuação Total:** $S_{total} = \sum_{i=1}^5 d_i$ (escala `0–10`).  
**Diferença pareada ($\Delta$):** $\Delta = S(C2) - S(C1)$.

### 4.3 Estrutura de Entrada e Saída do Juiz
O *system prompt* do juiz exige julgamento individual contra o oráculo, justificativa técnica objetiva (`reasoning`) antes da nota inteira (`score` de 0 a 2) e a **regra anti-*name-dropping***. O *user prompt* fornece identificador do caso, condição experimental (`C1/C2`), orientação `fixed -> buggy`, `oracle.json`, `diff` e `review.json`.

---

## 5. Resultados Empíricos do Experimento Defects4J (`n = 50`)

O experimento completo foi executado sobre os **50 defeitos reais elegíveis** (`JacksonCore`: 19, `Time`: 14, `Csv`: 10, `Gson`: 7; `seed = 42`), totalizando **100 revisões** (uma execução por caso e condição) com `gpt-oss:120b` (`T = 0.1`) avaliadas por `gemini-3.1-pro-preview` (`T = 0.0`). O relatório estatístico completo está em [DEFECTS4J_RESULTS.md](DEFECTS4J_RESULTS.md) e 12 estudos de caso completos (3 por projeto) estão em [examples/README.md](examples/README.md).

### 5.1 Notas Médias Atribuídas pelo Juiz por Dimensão (`n = 50` pares)

| Dimensão (`n = 50` pares) | Média C1 ± DP | Média C2 ± DP | $\Delta$ (C2 − C1) | `C2>C1 / = / C1>C2` | $d_z$ | Wilcoxon $p$ (bilat.) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **1. Detecção do Defeito** | 1.88 ± 0.44 | 1.92 ± 0.34 | +0.04 | `1 / 49 / 0` | 0.14 | 0.784 |
| **2. Consciência Interprocedural (primária)** | **0.60 ± 0.57** | **1.58 ± 0.76** | **+0.98 ± 0.87** | **`37 / 10 / 3`** | **1.13** *(muito grande)* | **< 0.001** |
| **3. Explicação Causal** | 1.86 ± 0.45 | 1.92 ± 0.34 | +0.06 | `2 / 48 / 0` | 0.19 | 0.590 |
| **4. Acionabilidade** | 1.86 ± 0.45 | 1.96 ± 0.28 | +0.10 | `4 / 46 / 0` | 0.27 | 0.298 |
| **5. Grounding / Não-Alucinação** | 1.76 ± 0.48 | 1.92 ± 0.27 | +0.16 | `8 / 41 / 1` | 0.34 | 0.094 *(t: p=0.019)* |
| **TOTAL (Escala 0–10)** | **7.96 ± 1.78** | **9.30 ± 1.52** | **+1.34 ± 1.60** | **`39 / 7 / 4`** *(78% C2)* | **0.84** *(grande)* | **< 0.001** |

- **Distribuição das diferenças de nota total:** **78% (39/50)** maior nota de C2, **14% (7/50)** empate e **8% (4/50)** maior nota de C1.
- **Padrão principal:** o ganho reportado concentra-se na **consciência interprocedural** (`+0,98`), enquanto a **detecção do defeito** permanece praticamente inalterada (`+0,04`).

### 5.2 Desempenho por Estrato de Densidade de Chamadores e por Projeto

| Estrato (`caller_density`) | $n$ | $\Delta$ Interprocedural (Wilcoxon $p$) | $\Delta$ Total (Wilcoxon $p$) | `C2>C1 / = / C1>C2` |
| :--- | :---: | :---: | :---: | :---: |
| **`low` (1 chamador)** | 18 | +0.83 ($p = 0.0032$) | +1.22 ($p = 0.0015$) | `14 / 2 / 2` |
| **`medium` (2–5 chamadores)** | 21 | **+1.14** ($p = 0.0003$) | **+1.67** ($p = 0.0003$) | `17 / 3 / 1` |
| **`high` (6–10 chamadores)** | 11 | +0.91 ($p = 0.0273$) | +0.91 ($p = 0.0273$) | `8 / 2 / 1` |

**Por projeto:**
- **`Csv`** ($n = 10$): $\Delta_{\text{Total}} = +2.30$ ($p = 0.0039$), `9 / 1 / 0` — inclui `Csv-3` (`0/10` → `10/10`), que na auditoria qualitativa revelou uma **falha do juiz LLM** (ver alerta abaixo).
- **`Time`** ($n = 14$): $\Delta_{\text{Total}} = +1.43$ ($p = 0.0036$), `12 / 0 / 2` — destaque positivo para [`Time-23`](examples/Time/Time-23/CASE_STUDY.md) (`7/10` → `10/10`), no qual o CIA recupera `forTimeZone(...)` e C2 relaciona a falha ao chamador.
- **`JacksonCore`** ($n = 19$): $\Delta_{\text{Total}} = +0.95$ ($p = 0.0013$), `14 / 4 / 1`.
- **`Gson`** ($n = 7$): $\Delta_{\text{Total}} = +0.86$ ($p = 0.1875$), `4 / 2 / 1`.

> [!WARNING]
> **Achado qualitativo crítico ([`Csv-3`](examples/Csv/Csv-3/CASE_STUDY.md) — quando o juiz falha):** em `Csv-3`, o diff **removeu** `return END_OF_STREAM;`, fazendo com que `Lexer#readEscape()` passasse a retornar `c`. No entanto, C2 afirmou o oposto (*"always returns END_OF_STREAM"* — interpretação invertida) e, mesmo assim, recebeu **`10/10`** do `Gemini 3.1 Pro`. Esse achado confirma que um juiz LLM pode premiar explicações tecnicamente incorretas e reforça a necessidade de validação humana e cega (Seção 6.1).

### 5.3 Protocolo de Validação Humana (Trabalho Futuro)
Para calibrar a confiabilidade do juiz automatizado (*Wang et al., 2025*), o repositório já inclui o ferramental [`scripts/human-agreement.py`](../scripts/human-agreement.py) para amostragem cega (ocultando condição C1/C2 e notas do juiz) e cálculo de concordância entre anotadores humanos e o juiz (concordância exata, kappa de Cohen ponderado, Spearman e acordo no sinal de $\Delta$). A execução dessa anotação humana com avaliadores independentes não foi realizada neste ciclo e permanece como trabalho futuro prioritário.

---

## 6. Ameaças à Validade (*Threats to Validity*)

Seguindo a taxonomia clássica de Engenharia de Software Empírica (*Wohlin et al., 2012*), apresentamos as principais ameaças à validade do desenho experimental e as mitigações adotadas ou limitações assumidas.

### 6.1 Validade da Avaliação / Construto (*Construct Validity*)

1. **Juiz não cego à condição experimental e sem avaliação humana *(ameaça principal)*:**
   - **Descrição:** No protocolo implementado, o *user prompt* do juiz explicita `Condição Experimental: <C1/C2>`, de modo que o avaliador automatizado **não é cego** à condição avaliada. Além disso, **não foi conduzida avaliação humana** neste ciclo para aferir a concordância do juiz com anotadores humanos (*Wang et al., 2025*). Sem cegamento nem calibração humana, há risco de vieses sistemáticos (leniência, *verbosity bias* ou viés a favor de C2).
   - **Mitigações parciais aplicadas:** avaliação individual (*pointwise*, eliminando *position bias*), separação de famílias de modelos (`gpt-oss:120b` vs. `gemini-3.1-pro-preview`), saída `reasoning`-first sob `temperature = 0.0` e regra anti-*name-dropping* na Dimensão 2.
   - **Limitação assumida:** os resultados obtidos exclusivamente via juiz LLM devem ser interpretados como **notas reportadas por avaliação automatizada**, condicionadas à confiabilidade do juiz.

2. **Oráculo parcialmente dependente do CIA:**
   - **Descrição:** Os oráculos (`oracle.json`) combinam artefatos do Defects4J (`trigger_tests`, mensagem de commit, `report_url`) com `changed_method_ids` e `impacted_method_ids` extraídos pelo **próprio analisador CIA**. Isso introduz dependência parcial entre a variável independente (o contexto entregue a C2) e o gabarito usado para pontuar a consciência interprocedural.

3. **Juiz pode premiar explicações tecnicamente incorretas:**
   - **Evidência empírica direta ([`Csv-3`](examples/Csv/Csv-3/CASE_STUDY.md)):** Na auditoria manual da amostra, verificou-se que o revisor C2 inverteu a semântica do diff (`END_OF_STREAM` foi removido, mas C2 afirmou que o método passou a retorná-lo) e ainda assim recebeu **`10/10`** do `Gemini 3.1 Pro`.

4. **Operacionalização da rubrica e aproximação estática do CIA:**
   - A rubrica (`0–2` por dimensão) é reportada separadamente por dimensão para evitar distorções da soma linear (`0–10`).
   - Conforme detalhado em [CIA_STATIC_ANALYSIS.md](CIA_STATIC_ANALYSIS.md), o grafo de chamadas é estático (sem *Class Hierarchy Analysis* completa, sem arestas para `new`/`super(...)`/referências de método, `depth = 1`, limite global de `10` chamadores), medindo o efeito de uma **CIA estática leve**.

### 6.2 Validade Interna (*Internal Validity*)

1. **Possível memorização de defeitos históricos (*Sallou et al., 2024*):**
   - Bugs históricos do Defects4J são públicos e podem ter integrado o pré-treinamento dos LLMs revisores. Como C1 e C2 recebem exatamente o mesmo diff sob o mesmo modelo e temperatura, eventual memorização tende a elevar C1 e comprimir $\Delta = C2 - C1$, podendo reduzir o poder de discriminação em casos memorizados.

2. **Variabilidade das respostas dos LLMs:**
   - Mesmo com temperaturas baixas (`0.1` no revisor e `0.0` no juiz), modelos generativos apresentam estocasticidade. Como o experimento executou **apenas uma rodada por caso e condição**, a variância intra-caso entre execuções não foi quantificada empiricamente.

3. **Ausência de baseline com contexto alternativo:**
   - O experimento compara `Diff-Only (C1)` contra `Diff + CIA (C2)`, sem incluir um baseline intermediário com outra estratégia de contexto (ex.: arquivo completo modificado, recuperação lexical/RAG ou métodos aleatórios do repositório). Sem esse controle, não é possível separar completamente quanto do ganho advém especificamente das relações de chamada do CIA frente ao simples fornecimento de mais contexto de código.

4. **Ausência de reprodução funcional dos defeitos:**
   - O pipeline valida integridade Git, aplicabilidade do patch e construção estrutural do grafo/prompts, mas **não executa os `trigger_tests` em tempo de execução** (que exigiriam a instalação completa do Defects4J em Java 11).

### 6.3 Validade Externa (*External Validity*)

1. **Seleção condicionada à recuperação de chamadores (`callers >= 1`):**
   - A amostra de 50 casos foi sorteada (`seed = 42`) entre os **52 casos elegíveis** (de 86 bugs ativos) nos quais o CIA recuperou ao menos um chamador fora do diff. Assim, os resultados estimam o efeito do CIA **dado que existe contexto estrutural recuperável**, e não sobre todos os PRs de um repositório.

2. **Uma única configuração de modelos revisores e juiz:**
   - O estudo utilizou exclusivamente `gpt-oss:120b` como revisor e `gemini-3.1-pro-preview` como juiz. Os resultados podem variar em modelos de menor ou maior porte, arquiteturas distintas ou modelos especializados em código.

3. **Pull requests reconstruídos experimentalmente:**
   - Os diffs foram construídos na direção `fixed -> buggy` a partir de patches minimizados do Defects4J. Embora representem falhas reais, diferem de pull requests orgânicos de produção, que frequentemente misturam múltiplas funcionalidades, refatorações, testes e discussões contextuais.

4. **Restrição a projetos Java utilitários:**
   - Os quatro projetos (`JacksonCore`, `Time`, `Csv`, `Gson`) pertencem ao ecossistema Java e são bibliotecas utilitárias/parsers; arquiteturas com acoplamento dinâmico, injeção de dependência pesada ou linguagens dinamicamente tipadas podem exibir comportamento distinto.

### 6.4 Validade de Conclusão (*Conclusion Validity*)

1. **Notas ordinais e presença de empates:**
   - As notas por dimensão são ordinais (`0`, `1`, `2`) e apresentam elevada taxa de empates (especialmente em Detecção, Explicação Causal e Acionabilidade), violando a suposição de normalidade (Shapiro-Wilk $p < 0.001$). Por isso, o teste não paramétrico pareado **Wilcoxon signed-rank** é a referência principal, acompanhado de correção de Holm para dimensões secundárias.

2. **Estabilidade entre execuções não demonstrada:**
   - Os resultados decorrem de **uma única execução por caso e condição** (`50 × 2 = 100` revisões). Sem múltiplas rodadas independentes, não foi demonstrada a estabilidade estatística das diferenças frente à variabilidade estocástica do revisor e do juiz.

### 6.5 Conclusões e Trabalhos Futuros

- **Principais contribuições:**
  - Demonstração de uma integração viável e determinística entre análise estática de impacto (CIA) e revisão automatizada de código por LLMs.
  - Ganhos reportados pelo juiz concentrados sobretudo na **consciência interprocedural** (`0,60 → 1,58`, $\Delta = +0,98$), enquanto a **detecção do defeito** permanece praticamente inalterada (`1,88 → 1,92`, $\Delta = +0,04$).
- **Trabalhos futuros prioritários:**
  1. **Validação humana e cega** (utilizando `scripts/human-agreement.py`) e cegamento da condição `C1/C2` no próprio juiz automatizado.
  2. **Construção de oráculos independentes do CIA** (desacoplados da saída do analisador estático).
  3. **Repetição experimental** (múltiplas rodadas para medir estabilidade) e **comparação com outras estratégias de contexto** (baselines alternativos como arquivo inteiro ou recuperação lexical/RAG), além de diversificação de modelos revisores e juízes.

---

## 7. Inventário de Scripts e Comandos

Todos os comandos devem ser executados na raiz do repositório:

| Script | Finalidade | Exemplo de Uso (Linux / macOS) | Exemplo de Uso (Windows PowerShell) |
| :--- | :--- | :--- | :--- |
| **Preparador Defects4J** | Prepara commits `fixed -> buggy` a partir dos patches oficiais do Defects4J. | `python3 scripts/prepare-defects4j.py --all` | `python scripts/prepare-defects4j.py --all` |
| **Validador Defects4J** | Executa dry-run estrutural (`--mode both --depth 1 --dry-run`) e gera manifestos. | `python3 scripts/validate-defects4j.py --all` | `python scripts/validate-defects4j.py --all` |
| **Construtor do Dataset** | Fixa a amostra oficial (`n = 50`, `seed = 42`), estratifica e gera oráculos. | `python3 scripts/build-defects4j-dataset.py --sample-size 50 --seed 42` | `python scripts/build-defects4j-dataset.py --sample-size 50 --seed 42` |
| **Executor de Revisões** | Executa revisões C1 vs C2 sobre o dataset de 50 casos (`gpt-oss:120b`, `T = 0.1`). | `python3 scripts/run-defects4j-review.py` | `python scripts/run-defects4j-review.py` |
| **Avaliador LLM-as-a-Judge** | Executa julgamento individual (*pointwise*) com Gemini 3.1 Pro (`T = 0.0`). | `python3 scripts/evaluate-reviews.py --benchmark-dir output/defects4j-experiment/runs/run-1` | `python scripts/evaluate-reviews.py --benchmark-dir output/defects4j-experiment/runs/run-1` |
| **Análise Estatística** | Teste t pareado, Wilcoxon, IC 95%, d_z, variância (1 ou N rodadas). | `python3 scripts/statistical-analysis.py` | `python scripts/statistical-analysis.py` |
| **Validação Humana (Futuro)** | Subamostra cega para anotação e concordância juiz × humanos. | `python3 scripts/human-agreement.py sample` | `python scripts/human-agreement.py sample` |

---

## 8. Estrutura de Diretórios do Projeto

```text
impact-review/
├── .env                              # Configurações de API (Ollama Cloud e Gemini Juiz)
├── .env.example                      # Modelo de configuração documentado
├── pom.xml                           # Configuração Maven do projeto Java (JavaParser, JGit, Jackson)
├── src/
│   ├── main/java/...                 # Núcleo Java (CLI, Git/Diff, AST/CallGraph, CIA, LLM)
│   └── test/resources/defects4j/     # Fixtures versionadas de patches de referência (DiffParserTest)
├── data/                             # Ignorado pelo Git
│   ├── defects4j/                    # Clone do fork Defects4J (metadados, patches, trigger_tests)
│   ├── defects4j-cases/              # Casos preparados (fixed -> buggy) + manifest.json
│   └── joda-time/                    # Clone base local do Joda-Time (acelerador opcional)
├── scripts/
│   ├── prepare-defects4j.py          # Preparação automatizada de casos Defects4J
│   ├── validate-defects4j.py         # Validação estrutural (dry-run) e manifesto consolidado
│   ├── build-defects4j-dataset.py    # Fixação da amostra (n=50, seed=42), estratos e oráculos
│   ├── run-defects4j-review.py       # Executor de revisões C1 vs C2 sobre os 50 casos
│   ├── evaluate-reviews.py           # Motor central de avaliação LLM-as-a-Judge (Pointwise)
│   ├── evaluate-reviews.sh / .ps1    # Wrappers de execução da avaliação
│   ├── statistical-analysis.py       # Teste t pareado, Wilcoxon e variância entre rodadas
│   ├── human-agreement.py            # Subamostra cega e concordância juiz x humanos (trabalho futuro)
│   └── create-demo-repo.sh / .ps1    # Utilitário para cenário didático local
├── output/                           # Ignorado pelo Git
│   ├── defects4j/                    # Dry-runs, manifest.json e summary.md
│   └── defects4j-experiment/
│       ├── dataset-50.json / .md     # Manifesto oficial da amostra (n=50)
│       ├── oracles/                  # 50 oráculos (Defects4J + estrutura CIA)
│       └── runs/run-1/               # Revisões C1/C2, julgamentos e relatórios consolidados
└── docs/
    ├── PROJECT_GUIDE.md              # Este documento consolidado
    ├── DEFECTS4J_RESULTS.md          # Resultados detalhados do experimento Defects4J (n=50)
    ├── DEFECTS4J_SETUP_AND_PIPELINE.md # Guia de setup e pipeline automatizado Defects4J
    ├── CIA_STATIC_ANALYSIS.md        # Explicação técnica da análise estática de impacto (CIA)
    └── examples/                     # 12 estudos de caso completos (3 por projeto)
```

---

## 9. Referências Científicas

1. **Wang et al. (2025)**: *Can LLMs Replace Human Evaluators? An Empirical Study of LLM-as-a-Judge in Software Engineering*. Fundamenta o uso de avaliação individual (*pointwise*) baseada em saída (*output-based*) com critérios explícitos e discute vieses de juízes automatizados em Engenharia de Software.
2. **Tantithamthavorn et al. (2026)**: *RovoDev Code Reviewer: A Large-Scale Online Evaluation of LLM-based Code Review Automation at Atlassian*. Investiga a relação entre contexto fornecido ao LLM e a qualidade prática dos comentários de revisão de código (exatidão factual, explicação causal, acionabilidade e controle de alucinações).
3. **Göçmen, Cezayir e Tüzün (2025)**: *Enhanced code reviews using pull request based change impact analysis* (CHID: *Context-aware Hierarchical Impact Detection*). Fundamenta o uso de análise de impacto baseada em grafos de chamadas para apoiar revisões de pull requests.
4. **Just, Jalali e Ernst (2014)**: *Defects4J: A Database of Existing Faults to Enable Controlled Testing Studies for Java Programs* (ISSTA 2014). Benchmark de defeitos reais em projetos Java utilizado no experimento.
5. **Sallou, Durieux e Panichella (2024)**: *Breaking the Silence: the Threats of Using LLMs in Software Engineering* (ICSE-NIER 2024). Discute memorização e contaminação de dados em benchmarks públicos como ameaça à validade de estudos com LLMs.
6. **Bosu, Greiler e Bird (2015)**: *Characteristics of Useful Code Reviews: An Empirical Study at Microsoft* (MSR 2015). Referência clássica sobre utilidade e acionabilidade de comentários em revisões de código.
7. **Wohlin et al. (2012)**: *Experimentation in Software Engineering* (Springer, 2012). Taxonomia padrão para classificação e tratamento de ameaças à validade (*Construct*, *Internal*, *External* e *Conclusion Validity*).
