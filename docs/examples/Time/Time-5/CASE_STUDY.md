# Estudo de Caso: `Time-5` (Time)

> **Vitória de C1 em estrato low (9 → 8): exemplo transparente de caso em que C1 superou C2.**

## 1. Metadados e Oráculo (Defects4J)

- **Projeto / Bug:** `Time` / `Time-5`
- **Issue original:** https://github.com/JodaOrg/joda-time/issues/79
- **Revisão `fixed` (`HEAD~1`):** `a6cb59ed2280ab0a32995fa8b5f1a7b0d47cb815`
- **Commit `buggy` (`HEAD`):** `8859accc6c5b4c39df59c62b921a28ad4cd2c03a`
- **Mensagem do commit `fixed`:** `Fix handling of PeriodType when either years or months missing`
- **Estrato (`caller_density`):** `low` (1 chamadores recuperados)
- **Tipo de patch:** `mixed` (`+6` / `-12` linhas em 1 arquivo(s))
- **Sintoma nos `trigger_tests`:** `contract_validation_exception` (3 teste(s))

## 2. Diff do Pull Request (`fixed -> buggy`)

```diff
diff --git a/src/main/java/org/joda/time/Period.java b/src/main/java/org/joda/time/Period.java
index 5ea67a7..f404793 100644
--- a/src/main/java/org/joda/time/Period.java
+++ b/src/main/java/org/joda/time/Period.java
@@ -1625,19 +1625,13 @@
         int years = getYears();
         int months = getMonths();
         if (years != 0 || months != 0) {
-            long totalMonths = years * 12L + months;
-            if (type.isSupported(DurationFieldType.YEARS_TYPE)) {
-                int normalizedYears = FieldUtils.safeToInt(totalMonths / 12);
-                result = result.withYears(normalizedYears);
-                totalMonths = totalMonths - (normalizedYears * 12);
+            years = FieldUtils.safeAdd(years, months / 12);
+            months = months % 12;
+            if (years != 0) {
+                result = result.withYears(years);
             }
-            if (type.isSupported(DurationFieldType.MONTHS_TYPE)) {
-                int normalizedMonths = FieldUtils.safeToInt(totalMonths);
-                result = result.withMonths(normalizedMonths);
-                totalMonths = totalMonths - normalizedMonths;
-            }
-            if (totalMonths != 0) {
-                throw new UnsupportedOperationException("Unable to normalize as PeriodType is missing either years or months but period has a month/year amount: " + toString());
+            if (months != 0) {
+                result = result.withMonths(months);
             }
         }
         return result;
```

## 3. Análise Estática (CIA — profundidade 1)

- **Método(s) modificado(s):**
  - `org.joda.time.Period#normalizedStandard(org.joda.time.PeriodType)`
- **Chamadores recuperados (1, 100% `RESOLVED`):**
  - `org.joda.time.Period#normalizedStandard()`

## 4. Resultado C1 vs. C2 (Gemini 3.1 Pro — Pointwise)

| Dimensão | C1 (Diff-Only) | C2 (Diff + CIA) | Δ |
|---|---:|---:|---:|
| Detecção do Defeito | 2 / 2 | 2 / 2 | +0 |
| Consciência Interprocedural | 1 / 2 | 0 / 2 | -1 |
| Explicação Causal | 2 / 2 | 2 / 2 | +0 |
| Acionabilidade | 2 / 2 | 2 / 2 | +0 |
| Grounding / Não-Alucinação | 2 / 2 | 2 / 2 | +0 |
| **TOTAL** | **9 / 10** | **8 / 10** | **-1** |

- **Síntese do Juiz (C1):** The reviewer accurately detected the defect, explained the causal mechanism clearly, and provided a highly actionable suggestion to restore the correct behavior. The only minor gap is the lack of explicit interprocedural impact awareness regarding specific callers.
- **Síntese do Juiz (C2):** The reviewer accurately detected the defect, explained the causal mechanism, and provided a highly actionable fix. However, it lacked interprocedural impact awareness.

## 5. Artefatos Completos Nesta Pasta

- Diff e Oráculo: [`diff.patch`](diff.patch) | [`oracle.json`](oracle.json)
- Análise Estática (CIA): [`changed-methods.json`](changed-methods.json) | [`impacted-methods.json`](impacted-methods.json) | [`impact-context.txt`](impact-context.txt)
- Prompts enviados ao revisor (`gpt-oss:120b`): [`prompt-c1.txt`](prompt-c1.txt) | [`prompt-c2.txt`](prompt-c2.txt)
- Revisões geradas: [`review-c1.json`](review-c1.json) | [`review-c2.json`](review-c2.json)
- Julgamento pointwise (`gemini-3.1-pro-preview`): [`judge-c1.json`](judge-c1.json) | [`judge-c2.json`](judge-c2.json) | [`evaluation.md`](evaluation.md)
