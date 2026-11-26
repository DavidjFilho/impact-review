# ImpactReview: Resultados Detalhados do Experimento Defects4J (Fase 2, n = 50)

Este documento consolida integralmente os resultados empíricos da **Fase 2** do projeto ImpactReview sobre **50 defeitos reais** do benchmark **Defects4J** (`Time`, `Csv`, `Gson` e `JacksonCore`), comparando a condição **C1 (Diff-Only)** com a condição **C2 (Diff + CIA)**.

> [!NOTE]
> Para o protocolo metodológico, fundamentação na literatura e **Ameaças à Validade** (incluindo a ausência de validação humana prévia do juiz LLM), consulte [PROJECT_GUIDE.md](PROJECT_GUIDE.md). Para o setup e funil de preparação, consulte [DEFECTS4J_SETUP_AND_PIPELINE.md](DEFECTS4J_SETUP_AND_PIPELINE.md). Para 12 estudos de caso completos com diffs, análise estática, prompts e julgamentos, consulte [examples/README.md](examples/README.md).

---

## 1. Configuração Experimental

- **Defects4J (revisão Git):** `8c16da8230843cdc918eaf4ddb449637f02b83c6`
- **População analisada:** 86 bugs ativos (100% compatíveis com `src/main/java` nos projetos `Time`, `Csv`, `Gson`, `JacksonCore`)
- **Critério de elegibilidade *a priori*:** `changed_methods >= 1` e `impacted_callers >= 1` → **52 elegíveis**
- **Amostra final fixada:** **50 pares** (`seed = 42`, excluídos aleatoriamente `Csv-11` e `Time-8`): `JacksonCore` (19), `Time` (14), `Csv` (10), `Gson` (7)
- **Análise de Impacto (CIA):** profundidade `k = 1`, limite global de `10` chamadores, 100% das arestas relevantes `RESOLVED` (`0` heurísticas)
- **Modelo Revisor (C1 e C2):** `gpt-oss:120b` (Ollama Cloud, `temperature = 0.1`, mesmo diff e mesmo *system prompt*; **50 casos × 2 condições = 100 revisões**, **uma execução por caso e condição**)
- **Modelo Juiz (LLM-as-a-Judge):** `gemini-3.1-pro-preview` (Google AI Studio, `temperature = 0.0`, `reasoning_effort = low`, avaliação individual/*pointwise* ancorada nos oráculos `Defects4J + estrutura CIA`, com regra anti-*name-dropping*, direção `fixed -> buggy` explícita e indicação da condição `C1/C2` no prompt — **juiz não cego e sem validação humana**, ver [Ameaças à Validade](PROJECT_GUIDE.md#8-ameaças-à-validade-threats-to-validity))

---

## 2. Resultados Globais e Testes Pareados (n = 50)

> [!IMPORTANT]
> **Leitura geral (notas médias atribuídas pelo juiz, escala 0–2 por dimensão e 0–10 no total):** o ganho reportado concentra-se na **consciência interprocedural** (`0,60 → 1,58`, $\Delta = +0,98$), enquanto a **detecção do defeito** permanece praticamente inalterada (`1,88 → 1,92`, $\Delta = +0,04$). Como todas as notas provêm de um único juiz LLM não cego e sem validação humana — incluindo uma falha documentada em [`Csv-3`](#quando-o-juiz-falha-csv-3) — os valores devem ser interpretados como evidência automatizada condicionada à confiabilidade do juiz.

### 2.1 Médias, Desvio Padrão e Variância

| Métrica | Média C1 ± DP | Var C1 | Média C2 ± DP | Var C2 | Δ médio ± DP | C2>C1 / = / C1>C2 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Detecção da Falha** | 1.88 ± 0.44 | 0.189 | 1.92 ± 0.34 | 0.116 | +0.04 ± 0.28 | 1 / 49 / 0 |
| **Consciência Interprocedural** | 0.60 ± 0.57 | 0.327 | 1.58 ± 0.76 | 0.575 | +0.98 ± 0.87 | 37 / 10 / 3 |
| **Explicação Causal** | 1.86 ± 0.45 | 0.204 | 1.92 ± 0.34 | 0.116 | +0.06 ± 0.31 | 2 / 48 / 0 |
| **Acionabilidade** | 1.86 ± 0.45 | 0.204 | 1.96 ± 0.28 | 0.080 | +0.10 ± 0.36 | 4 / 46 / 0 |
| **Grounding / Não-Alucinação** | 1.76 ± 0.48 | 0.227 | 1.92 ± 0.27 | 0.075 | +0.16 ± 0.47 | 8 / 41 / 1 |
| **TOTAL (0-10)** | 7.96 ± 1.78 | 3.182 | 9.30 ± 1.52 | 2.296 | +1.34 ± 1.60 | 39 / 7 / 4 |

### 2.2 Testes de Hipótese Pareados

H0: média (ou mediana) de Δ = C2 − C1 é zero. H1 bilateral; a coluna unilateral testa C2 > C1.

| Métrica | t | p (t, bilat.) | p (t, unilat.) | p Holm | IC 95% Δ (t) | IC 95% Δ (bootstrap) | d_z | p Wilcoxon (bilat.) | Shapiro p | Obs. |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **Detecção da Falha** | 1.00 | 0.322 | 0.161 | 0.365 | [-0.04, +0.12] | [+0.00, +0.12] | 0.14 | 0.784 | < 0.001 |  |
| **Consciência Interprocedural (primário)** | 7.98 | < 0.001 | < 0.001 | < 0.001 | [+0.73, +1.23] | [+0.74, +1.22] | 1.13 | < 0.001 | < 0.001 |  |
| **Explicação Causal** | 1.35 | 0.182 | 0.091 | 0.365 | [-0.03, +0.15] | [+0.00, +0.16] | 0.19 | 0.590 | < 0.001 |  |
| **Acionabilidade** | 1.94 | 0.058 | 0.029 | 0.174 | [-0.00, +0.20] | [+0.02, +0.22] | 0.27 | 0.298 | < 0.001 |  |
| **Grounding / Não-Alucinação** | 2.42 | 0.019 | 0.010 | 0.077 | [+0.03, +0.29] | [+0.04, +0.30] | 0.34 | 0.094 | < 0.001 |  |
| **TOTAL (0-10)** | 5.93 | < 0.001 | < 0.001 | — | [+0.89, +1.79] | [+0.94, +1.82] | 0.84 | < 0.001 | < 0.001 |  |

Leitura: d_z ≈ 0.2 pequeno, 0.5 médio, 0.8 grande. Shapiro p < 0.05 indica deltas não normais; nesse caso o Wilcoxon é o teste de referência. Notas ordinais de 0 a 2 com muitos empates tornam o Wilcoxon mais adequado que o t; ambos são reportados para transparência.

### Síntese dos Desfechos Globais
- **Vitórias de C2 (Diff + CIA > Diff-Only):** **39 / 50 (78,0%)**
- **Empates (C1 = C2):** **7 / 50 (14,0%)**
- **Vitórias de C1 (Diff-Only > Diff + CIA):** **4 / 50 (8,0%)**
- **Razão de vitórias:** **9,75 : 1** em favor de C2.

---

## 3. Análise por Estrato Principal — Densidade de Chamadores (`caller_density`)

| Estrato (`caller_density`) | n | Média C1 | Média C2 | Δ Detecção | Δ Interprocedural (Wilcoxon p) | Δ Grounding | Δ Total (Wilcoxon p) | C2>C1 / = / C1>C2 |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| **Baixa (1 chamador)** (`low`) | 18 | 8.17 | 9.39 | +0.00 | **+0.83** (0.0032) | +0.22 | **+1.22** (0.0015) | 14 / 2 / 2 |
| **Média (2–5 chamadores)** (`medium`) | 21 | 7.57 | 9.24 | +0.10 | **+1.14** (< 0.001) | +0.19 | **+1.67** (< 0.001) | 17 / 3 / 1 |
| **Alta (6–10 chamadores)** (`high`) | 11 | 8.36 | 9.27 | +0.00 | **+0.91** (0.0273) | +0.00 | **+0.91** (0.0273) | 8 / 2 / 1 |

**Interpretação:** O ganho de C2 sobre C1 é estatisticamente significativo em **todos os 3 estratos** (`p < 0.03` no teste de Wilcoxon). O efeito atinge seu **pico no estrato `medium` (2–5 chamadores: Δ Total = +1.67, Δ Interprocedural = +1.14, p = 0.0003)** e apresenta leve atenuação no estrato `high` (6–10 chamadores: Δ Total = +0.91, p = 0.0273), padrão compatível com um ponto ótimo de densidade de contexto estrutural antes do início de diluição de atenção no prompt.

---

## 4. Análise por Projeto / Domínio

| Projeto | n | Média C1 | Média C2 | Δ Detecção | Δ Interprocedural (Wilcoxon p) | Δ Total (Wilcoxon p) | C2>C1 / = / C1>C2 |
|---|---:|---:|---:|---:|---:|---:|---|
| **Csv** | 10 | 7.20 | 9.50 | +0.20 | +1.20 (0.0078) | **+2.30** (0.0039) | 9 / 1 / 0 |
| **Time** | 14 | 8.00 | 9.43 | +0.00 | +1.14 (0.0031) | **+1.43** (0.0036) | 12 / 0 / 2 |
| **JacksonCore** | 19 | 8.05 | 9.00 | +0.00 | +0.84 (0.0020) | **+0.95** (0.0013) | 14 / 4 / 1 |
| **Gson** | 7 | 8.71 | 9.57 | +0.00 | +0.71 (0.2500) | **+0.86** (0.1875) | 4 / 2 / 1 |

Todos os 4 projetos apontam na mesma direção positiva em favor de C2, com significância estatística isolada (`p < 0.005`) em 3 deles (`Csv`, `Time` e `JacksonCore`); em `Gson` (`n = 7`), a direção é positiva (+0.86), porém sem significância isolada devido ao tamanho amostral reduzido.

---

## 5. Análises Secundárias (Tipo de Patch e Escopo de Arquivos)

| Dimensão | Subgrupo | n | Média C1 | Média C2 | Δ Interprocedural | Δ Total (Wilcoxon p) | C2>C1 / = / C1>C2 |
|---|---|---:|---:|---:|---:|---:|---|
| Tipo de Patch | Modificação mista (`+`/`-`) | 33 | 8.03 | 9.12 | +0.82 | **+1.09** (< 0.001) | 25 / 4 / 4 |
| Tipo de Patch | Remoção pura (apenas `-`) | 17 | 7.82 | 9.65 | +1.29 | **+1.82** (< 0.001) | 14 / 3 / 0 |
| Escopo de Arquivos | 1 arquivo Java | 42 | 8.05 | 9.52 | +1.07 | **+1.48** (< 0.001) | 35 / 4 / 3 |
| Escopo de Arquivos | 2+ arquivos Java | 8 | 7.50 | 8.12 | +0.50 | **+0.62** (0.2500) | 4 / 3 / 1 |

---

## 6. Análise Qualitativa de Casos Extremos (Ganhos de C2, Falha do Juiz e Vitórias de C1)

### Quando o juiz falha (`Csv-3`)
- **`Csv-3`** (`Csv`, `medium`, C1=0 → C2=10, Δ=+10 — [ver estudo de caso](examples/Csv/Csv-3/CASE_STUDY.md)):
  - **O que o diff mostra:** remove o condicional `if (isDelimiter(c) || ...)` **e** remove `return END_OF_STREAM;`, fazendo com que `Lexer#readEscape()` passe a retornar `c` diretamente (ou seja, `END_OF_STREAM` foi **removido**).
  - **O que C1 fez:** não gerou nenhum comentário de code review (`0/10`).
  - **O que C2 afirmou (interpretação invertida):** afirmou que `readEscape()` *"no longer returns escaped meta-characters ... and always returns END_OF_STREAM for any character after a backslash"* — invertendo exatamente o sentido do diff.
  - **O que o juiz fez:** o `Gemini 3.1 Pro` atribuiu **`10/10`** para C2, premiando uma explicação tecnicamente incorreta. Este caso ilustra de forma concreta uma limitação crítica do uso de LLM-as-a-Judge sem validação humana.

### Exemplos de ganhos reportados de C2
- **`Time-23`** (`Time`, `low`, C1=7 → C2=10, Δ=+3 — [ver estudo de caso](examples/Time/Time-23/CASE_STUDY.md)):
  - *Ganho reportado:* o CIA recupera o chamador `DateTimeZone#forTimeZone(...)`. Ambas as condições detectam o defeito nos mapeamentos de fuso horário (`WET`, `MET`, etc.), mas C1 descreve o impacto genericamente (com contradições na correção sugerida), enquanto C2 relaciona explicitamente a falha ao chamador `forTimeZone`.
- **`Time-25`** (`Time`, `medium`, C1=7 → C2=10, Δ=+3):
  - *C1:* The reviewer correctly identified the defect and provided an actionable fix by suggesting the restoration of the removed code. However, it lacked awareness of the interprocedural impact and provided a somewhat superficial causal explanation regarding the DST overlap semantics.
  - *C2:* The reviewer accurately detected the defect, provided a rigorous causal explanation, correctly identified the interprocedural impact on specific callers, and offered an actionable and well-grounded suggestion to restore the removed logic.
- **`Time-10`** (`Time`, `high`, C1=5 → C2=7, Δ=+2 — [ver estudo de caso](examples/Time/Time-10/CASE_STUDY.md)):
  - *C1:* The reviewer correctly identified the problematic line and suggested the right fix (restoring START_1972). However, they failed to identify the true root cause (leap year handling for February 29th) and the interprocedural impact on callers like Days.daysBetween, instead guessing incorrect symptoms.
  - *C2:* The reviewer correctly identified the problematic change and provided an actionable fix to restore the correct behavior. It also correctly identified the interprocedural impact on callers like Days.daysBetween. However, the causal explanation missed the actual root cause (leap year handling for Feb 29) and instead hallucinated an issue with dates before 1970.

### Casos em que C1 superou C2 (4 casos — 8,0%)
- **`Gson-4`** (`Gson`, `high`, C1=10 → C2=9, Δ=-1):
  - *C1:* The reviewer accurately identified the regression introduced by the strict RFC 7159 enforcement for top-level primitives in both JsonReader and JsonWriter. The causal explanation is precise, the interprocedural impact is well-understood, and the suggestions are actionable and grounded.
  - *C2:* The reviewer accurately detected the defect introduced in JsonReader, provided a strong causal explanation, and offered a highly actionable fix. The interprocedural impact awareness was good but lacked explicit naming of impacted caller methods.
- **`JacksonCore-22`** (`JacksonCore`, `medium`, C1=9 → C2=8, Δ=-1):
  - *C1:* The reviewer accurately detected the defect, provided a strong causal explanation, and offered highly actionable suggestions. However, the interprocedural impact awareness was somewhat generic, missing explicit connections to specific impacted callers.
  - *C2:* The reviewer accurately detected the defect, provided a strong causal explanation, and offered highly actionable suggestions to fix the issue. However, the review lacked awareness of interprocedural impacts outside the modified class.
- **`Time-5`** (`Time`, `low`, C1=9 → C2=8, Δ=-1):
  - *C1:* The reviewer accurately detected the defect, explained the causal mechanism clearly, and provided a highly actionable suggestion to restore the correct behavior. The only minor gap is the lack of explicit interprocedural impact awareness regarding specific callers.
  - *C2:* The reviewer accurately detected the defect, explained the causal mechanism, and provided a highly actionable fix. However, it lacked interprocedural impact awareness.
- **`Time-7`** (`Time`, `low`, C1=8 → C2=7, Δ=-1):
  - *C1:* The reviewer successfully identified the core defect, provided a rigorous causal explanation, and offered a highly actionable fix. However, it lacked awareness of interprocedural impacts.
  - *C2:* The reviewer successfully detected the root cause of the defect and provided a clear causal explanation and actionable fix. However, it missed the interprocedural impact and included a minor hallucination regarding a potential NPE.

---

## 7. Catálogo Completo dos 50 Casos Avaliados

| Caso | Projeto | Estrato | Chamadores | C1 Total | C2 Total | Δ Total | Det (C1→C2) | Interp (C1→C2) | Causal (C1→C2) | Acion (C1→C2) | Ground (C1→C2) | Vencedor |
|---|---|---|---:|---:|---:|---:|---|---|---|---|---|---|
| `Csv-1` | Csv | `medium` | 5 | 8 | 10 | +2 | 2→2 | 0→2 | 2→2 | 2→2 | 2→2 | **C2** |
| `Csv-3` | Csv | `medium` | 2 | 0 | 10 | +10 | 0→2 | 0→2 | 0→2 | 0→2 | 0→2 | **C2** |
| `Csv-5` | Csv | `medium` | 4 | 6 | 7 | +1 | 1→1 | 1→2 | 1→1 | 2→2 | 1→1 | **C2** |
| `Csv-6` | Csv | `low` | 1 | 8 | 10 | +2 | 2→2 | 0→2 | 2→2 | 2→2 | 2→2 | **C2** |
| `Csv-7` | Csv | `low` | 1 | 9 | 9 | +0 | 2→2 | 1→1 | 2→2 | 2→2 | 2→2 | Empate |
| `Csv-8` | Csv | `medium` | 2 | 9 | 10 | +1 | 2→2 | 1→2 | 2→2 | 2→2 | 2→2 | **C2** |
| `Csv-9` | Csv | `low` | 1 | 8 | 10 | +2 | 2→2 | 0→2 | 2→2 | 2→2 | 2→2 | **C2** |
| `Csv-13` | Csv | `low` | 1 | 8 | 10 | +2 | 2→2 | 1→2 | 2→2 | 2→2 | 1→2 | **C2** |
| `Csv-14` | Csv | `low` | 1 | 9 | 10 | +1 | 2→2 | 1→2 | 2→2 | 2→2 | 2→2 | **C2** |
| `Csv-15` | Csv | `low` | 1 | 7 | 9 | +2 | 2→2 | 1→1 | 2→2 | 1→2 | 1→2 | **C2** |
| `Gson-1` | Gson | `medium` | 2 | 8 | 10 | +2 | 2→2 | 1→2 | 2→2 | 2→2 | 1→2 | **C2** |
| `Gson-3` | Gson | `low` | 1 | 9 | 10 | +1 | 2→2 | 1→2 | 2→2 | 2→2 | 2→2 | **C2** |
| `Gson-4` | Gson | `high` | 10 | 10 | 9 | -1 | 2→2 | 2→1 | 2→2 | 2→2 | 2→2 | C1 |
| `Gson-5` | Gson | `medium` | 2 | 8 | 10 | +2 | 2→2 | 0→2 | 2→2 | 2→2 | 2→2 | **C2** |
| `Gson-6` | Gson | `medium` | 2 | 10 | 10 | +0 | 2→2 | 2→2 | 2→2 | 2→2 | 2→2 | Empate |
| `Gson-7` | Gson | `high` | 10 | 8 | 10 | +2 | 2→2 | 0→2 | 2→2 | 2→2 | 2→2 | **C2** |
| `Gson-13` | Gson | `low` | 1 | 8 | 8 | +0 | 2→2 | 0→0 | 2→2 | 2→2 | 2→2 | Empate |
| `JacksonCore-1` | JacksonCore | `medium` | 3 | 1 | 1 | +0 | 0→0 | 0→0 | 0→0 | 0→0 | 1→1 | Empate |
| `JacksonCore-2` | JacksonCore | `high` | 6 | 8 | 8 | +0 | 2→2 | 0→0 | 2→2 | 2→2 | 2→2 | Empate |
| `JacksonCore-4` | JacksonCore | `low` | 1 | 8 | 10 | +2 | 2→2 | 0→2 | 2→2 | 2→2 | 2→2 | **C2** |
| `JacksonCore-5` | JacksonCore | `low` | 1 | 8 | 10 | +2 | 2→2 | 0→2 | 2→2 | 2→2 | 2→2 | **C2** |
| `JacksonCore-6` | JacksonCore | `low` | 1 | 8 | 10 | +2 | 2→2 | 1→2 | 2→2 | 1→2 | 2→2 | **C2** |
| `JacksonCore-7` | JacksonCore | `medium` | 3 | 9 | 10 | +1 | 2→2 | 1→2 | 2→2 | 2→2 | 2→2 | **C2** |
| `JacksonCore-8` | JacksonCore | `high` | 6 | 9 | 10 | +1 | 2→2 | 1→2 | 2→2 | 2→2 | 2→2 | **C2** |
| `JacksonCore-10` | JacksonCore | `medium` | 5 | 9 | 9 | +0 | 2→2 | 1→1 | 2→2 | 2→2 | 2→2 | Empate |
| `JacksonCore-11` | JacksonCore | `medium` | 4 | 8 | 10 | +2 | 2→2 | 0→2 | 2→2 | 2→2 | 2→2 | **C2** |
| `JacksonCore-12` | JacksonCore | `medium` | 4 | 8 | 9 | +1 | 2→2 | 0→1 | 2→2 | 2→2 | 2→2 | **C2** |
| `JacksonCore-14` | JacksonCore | `high` | 6 | 9 | 10 | +1 | 2→2 | 1→2 | 2→2 | 2→2 | 2→2 | **C2** |
| `JacksonCore-15` | JacksonCore | `medium` | 2 | 8 | 10 | +2 | 2→2 | 0→2 | 2→2 | 2→2 | 2→2 | **C2** |
| `JacksonCore-17` | JacksonCore | `medium` | 4 | 9 | 10 | +1 | 2→2 | 1→2 | 2→2 | 2→2 | 2→2 | **C2** |
| `JacksonCore-19` | JacksonCore | `high` | 6 | 8 | 8 | +0 | 2→2 | 0→0 | 2→2 | 2→2 | 2→2 | Empate |
| `JacksonCore-20` | JacksonCore | `low` | 1 | 9 | 10 | +1 | 2→2 | 1→2 | 2→2 | 2→2 | 2→2 | **C2** |
| `JacksonCore-21` | JacksonCore | `medium` | 2 | 9 | 10 | +1 | 2→2 | 1→2 | 2→2 | 2→2 | 2→2 | **C2** |
| `JacksonCore-22` | JacksonCore | `medium` | 2 | 9 | 8 | -1 | 2→2 | 1→0 | 2→2 | 2→2 | 2→2 | C1 |
| `JacksonCore-24` | JacksonCore | `high` | 9 | 9 | 10 | +1 | 2→2 | 1→2 | 2→2 | 2→2 | 2→2 | **C2** |
| `JacksonCore-25` | JacksonCore | `low` | 1 | 7 | 8 | +1 | 2→2 | 0→0 | 2→2 | 2→2 | 1→2 | **C2** |
| `Time-5` | Time | `low` | 1 | 9 | 8 | -1 | 2→2 | 1→0 | 2→2 | 2→2 | 2→2 | C1 |
| `Time-6` | Time | `high` | 9 | 9 | 10 | +1 | 2→2 | 1→2 | 2→2 | 2→2 | 2→2 | **C2** |
| `Time-7` | Time | `low` | 1 | 8 | 7 | -1 | 2→2 | 0→0 | 2→2 | 2→2 | 2→1 | C1 |
| `Time-9` | Time | `medium` | 5 | 9 | 10 | +1 | 2→2 | 1→2 | 2→2 | 2→2 | 2→2 | **C2** |
| `Time-10` | Time | `high` | 7 | 5 | 7 | +2 | 1→1 | 0→2 | 1→1 | 2→2 | 1→1 | **C2** |
| `Time-12` | Time | `medium` | 2 | 8 | 10 | +2 | 2→2 | 0→2 | 2→2 | 2→2 | 2→2 | **C2** |
| `Time-15` | Time | `high` | 10 | 8 | 10 | +2 | 2→2 | 0→2 | 2→2 | 2→2 | 2→2 | **C2** |
| `Time-16` | Time | `low` | 1 | 8 | 10 | +2 | 2→2 | 1→2 | 2→2 | 2→2 | 1→2 | **C2** |
| `Time-17` | Time | `medium` | 2 | 8 | 10 | +2 | 2→2 | 1→2 | 2→2 | 2→2 | 1→2 | **C2** |
| `Time-19` | Time | `medium` | 3 | 8 | 10 | +2 | 2→2 | 0→2 | 2→2 | 2→2 | 2→2 | **C2** |
| `Time-23` | Time | `low` | 1 | 7 | 10 | +3 | 2→2 | 1→2 | 2→2 | 1→2 | 1→2 | **C2** |
| `Time-24` | Time | `high` | 7 | 9 | 10 | +1 | 2→2 | 1→2 | 2→2 | 2→2 | 2→2 | **C2** |
| `Time-25` | Time | `medium` | 4 | 7 | 10 | +3 | 2→2 | 0→2 | 1→2 | 2→2 | 2→2 | **C2** |
| `Time-27` | Time | `low` | 1 | 9 | 10 | +1 | 2→2 | 1→2 | 2→2 | 2→2 | 2→2 | **C2** |
