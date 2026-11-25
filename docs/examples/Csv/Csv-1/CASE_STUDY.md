# Estudo de Caso: `Csv-1` (Csv)

> **Miopia clássica do diff (8 → 10): C2 conecta ExtendedBufferedReader#read() ao impacto no CSVLexer.**

## 1. Metadados e Oráculo (Defects4J)

- **Projeto / Bug:** `Csv` / `Csv-1`
- **Issue original:** https://issues.apache.org/jira/browse/CSV-75
- **Revisão `fixed` (`HEAD~1`):** `de1838ea067f3fbc4c7c21b9eeae077c739ecb73`
- **Commit `buggy` (`HEAD`):** `6ce22df261e193b0603059b25fc5960c5d77060c`
- **Mensagem do commit `fixed`:** `CSV-75 ExtendedBufferReader does not handle EOL consistently`
- **Estrato (`caller_density`):** `medium` (5 chamadores recuperados)
- **Tipo de patch:** `mixed` (`+1` / `-1` linhas em 1 arquivo(s))
- **Sintoma nos `trigger_tests`:** `assertion_value_mismatch` (1 teste(s))

## 2. Diff do Pull Request (`fixed -> buggy`)

```diff
diff --git a/src/main/java/org/apache/commons/csv/ExtendedBufferedReader.java b/src/main/java/org/apache/commons/csv/ExtendedBufferedReader.java
index 219fe68..563ece1 100644
--- a/src/main/java/org/apache/commons/csv/ExtendedBufferedReader.java
+++ b/src/main/java/org/apache/commons/csv/ExtendedBufferedReader.java
@@ -55,7 +55,7 @@
     @Override
     public int read() throws IOException {
         int current = super.read();
-        if (current == '\r' || (current == '\n' && lastChar != '\r')) {
+        if (current == '\n') {
             lineCounter++;
         }
         lastChar = current;
```

## 3. Análise Estática (CIA — profundidade 1)

- **Método(s) modificado(s):**
  - `org.apache.commons.csv.ExtendedBufferedReader#read()`
- **Chamadores recuperados (5, 100% `RESOLVED`):**
  - `org.apache.commons.csv.CSVLexer#nextToken(org.apache.commons.csv.Token)`
  - `org.apache.commons.csv.CSVLexer#simpleTokenLexer(org.apache.commons.csv.Token,int)`
  - `org.apache.commons.csv.CSVLexer#encapsulatedTokenLexer(org.apache.commons.csv.Token,int)`
  - `org.apache.commons.csv.Lexer#readEscape(int)`
  - `org.apache.commons.csv.Lexer#isEndOfLine(int)`

## 4. Resultado C1 vs. C2 (Gemini 3.1 Pro — Pointwise)

| Dimensão | C1 (Diff-Only) | C2 (Diff + CIA) | Δ |
|---|---:|---:|---:|
| Detecção do Defeito | 2 / 2 | 2 / 2 | +0 |
| Consciência Interprocedural | 0 / 2 | 2 / 2 | +2 |
| Explicação Causal | 2 / 2 | 2 / 2 | +0 |
| Acionabilidade | 2 / 2 | 2 / 2 | +0 |
| Grounding / Não-Alucinação | 2 / 2 | 2 / 2 | +0 |
| **TOTAL** | **8 / 10** | **10 / 10** | **+2** |

- **Síntese do Juiz (C1):** O revisor identificou com precisão a causa raiz do defeito, explicou a falha lógica de forma clara e forneceu a correção exata. No entanto, a análise foi restrita ao escopo do método alterado, sem demonstrar consciência dos impactos interprocedurais nos componentes de Lexer do parser CSV.
- **Síntese do Juiz (C2):** O revisor realizou uma análise impecável. Identificou corretamente a causa raiz do defeito (falha no tratamento de '\r'), explicou detalhadamente a regressão lógica, apontou os impactos interprocedurais reais no CSVLexer e forneceu a correção exata esperada pelo oráculo.

## 5. Artefatos Completos Nesta Pasta

- Diff e Oráculo: [`diff.patch`](diff.patch) | [`oracle.json`](oracle.json)
- Análise Estática (CIA): [`changed-methods.json`](changed-methods.json) | [`impacted-methods.json`](impacted-methods.json) | [`impact-context.txt`](impact-context.txt)
- Prompts enviados ao revisor (`gpt-oss:120b`): [`prompt-c1.txt`](prompt-c1.txt) | [`prompt-c2.txt`](prompt-c2.txt)
- Revisões geradas: [`review-c1.json`](review-c1.json) | [`review-c2.json`](review-c2.json)
- Julgamento pointwise (`gemini-3.1-pro-preview`): [`judge-c1.json`](judge-c1.json) | [`judge-c2.json`](judge-c2.json) | [`evaluation.md`](evaluation.md)
