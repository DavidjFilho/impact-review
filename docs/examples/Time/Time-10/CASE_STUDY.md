# Estudo de Caso: `Time-10` (Time)

> **Caso desafiador sem efeito teto (5 → 7, estrato high): bug sutil de ano bissexto (1972) em MonthDay.**

## 1. Metadados e Oráculo (Defects4J)

- **Projeto / Bug:** `Time` / `Time-10`
- **Issue original:** https://github.com/JodaOrg/joda-time/issues/22
- **Revisão `fixed` (`HEAD~1`):** `3a413d7844c22dc6ddd50bf5d0d55ff3589e47ac`
- **Commit `buggy` (`HEAD`):** `cf6054c464d397a818536b7438d7ed4259831c3f`
- **Mensagem do commit `fixed`:** `Days.daysBetween fails for MonthDay`
- **Estrato (`caller_density`):** `high` (7 chamadores recuperados)
- **Tipo de patch:** `mixed` (`+1` / `-2` linhas em 1 arquivo(s))
- **Sintoma nos `trigger_tests`:** `parsing_bounds_or_domain_exception` (2 teste(s))

## 2. Diff do Pull Request (`fixed -> buggy`)

```diff
diff --git a/src/main/java/org/joda/time/base/BaseSingleFieldPeriod.java b/src/main/java/org/joda/time/base/BaseSingleFieldPeriod.java
index 839d3b8..91b2c5c 100644
--- a/src/main/java/org/joda/time/base/BaseSingleFieldPeriod.java
+++ b/src/main/java/org/joda/time/base/BaseSingleFieldPeriod.java
@@ -49,7 +49,6 @@
     /** Serialization version. */
     private static final long serialVersionUID = 9386874258972L;
     /** The start of 1972. */
-    private static final long START_1972 = 2L * 365L * 86400L * 1000L;
 
     /** The period in the units of this period. */
     private volatile int iPeriod;
@@ -102,7 +101,7 @@
             throw new IllegalArgumentException("ReadablePartial objects must be contiguous");
         }
         Chronology chrono = DateTimeUtils.getChronology(start.getChronology()).withUTC();
-        int[] values = chrono.get(zeroInstance, chrono.set(start, START_1972), chrono.set(end, START_1972));
+        int[] values = chrono.get(zeroInstance, chrono.set(start, 0L), chrono.set(end, 0L));
         return values[0];
     }
```

## 3. Análise Estática (CIA — profundidade 1)

- **Método(s) modificado(s):**
  - `org.joda.time.base.BaseSingleFieldPeriod#between(org.joda.time.ReadablePartial,org.joda.time.ReadablePartial,org.joda.time.ReadablePeriod)`
- **Chamadores recuperados (7, 100% `RESOLVED`):**
  - `org.joda.time.Days#daysBetween(org.joda.time.ReadablePartial,org.joda.time.ReadablePartial)`
  - `org.joda.time.Hours#hoursBetween(org.joda.time.ReadablePartial,org.joda.time.ReadablePartial)`
  - `org.joda.time.Minutes#minutesBetween(org.joda.time.ReadablePartial,org.joda.time.ReadablePartial)`
  - `org.joda.time.Months#monthsBetween(org.joda.time.ReadablePartial,org.joda.time.ReadablePartial)`
  - `org.joda.time.Seconds#secondsBetween(org.joda.time.ReadablePartial,org.joda.time.ReadablePartial)`
  - `org.joda.time.Weeks#weeksBetween(org.joda.time.ReadablePartial,org.joda.time.ReadablePartial)`
  - `org.joda.time.Years#yearsBetween(org.joda.time.ReadablePartial,org.joda.time.ReadablePartial)`

## 4. Resultado C1 vs. C2 (Gemini 3.1 Pro — Pointwise)

| Dimensão | C1 (Diff-Only) | C2 (Diff + CIA) | Δ |
|---|---:|---:|---:|
| Detecção do Defeito | 1 / 2 | 1 / 2 | +0 |
| Consciência Interprocedural | 0 / 2 | 2 / 2 | +2 |
| Explicação Causal | 1 / 2 | 1 / 2 | +0 |
| Acionabilidade | 2 / 2 | 2 / 2 | +0 |
| Grounding / Não-Alucinação | 1 / 2 | 1 / 2 | +0 |
| **TOTAL** | **5 / 10** | **7 / 10** | **+2** |

- **Síntese do Juiz (C1):** The reviewer correctly identified the problematic line and suggested the right fix (restoring START_1972). However, they failed to identify the true root cause (leap year handling for February 29th) and the interprocedural impact on callers like Days.daysBetween, instead guessing incorrect symptoms.
- **Síntese do Juiz (C2):** The reviewer correctly identified the problematic change and provided an actionable fix to restore the correct behavior. It also correctly identified the interprocedural impact on callers like Days.daysBetween. However, the causal explanation missed the actual root cause (leap year handling for Feb 29) and instead hallucinated an issue with dates before 1970.

## 5. Artefatos Completos Nesta Pasta

- Diff e Oráculo: [`diff.patch`](diff.patch) | [`oracle.json`](oracle.json)
- Análise Estática (CIA): [`changed-methods.json`](changed-methods.json) | [`impacted-methods.json`](impacted-methods.json) | [`impact-context.txt`](impact-context.txt)
- Prompts enviados ao revisor (`gpt-oss:120b`): [`prompt-c1.txt`](prompt-c1.txt) | [`prompt-c2.txt`](prompt-c2.txt)
- Revisões geradas: [`review-c1.json`](review-c1.json) | [`review-c2.json`](review-c2.json)
- Julgamento pointwise (`gemini-3.1-pro-preview`): [`judge-c1.json`](judge-c1.json) | [`judge-c2.json`](judge-c2.json) | [`evaluation.md`](evaluation.md)
