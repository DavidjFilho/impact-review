# Estudo de Caso: `Csv-6` (Csv)

> **Estrato low + remoção pura (8 → 10): um único chamador já esclarece o contrato de CSVRecord#toMap().**

## 1. Metadados e Oráculo (Defects4J)

- **Projeto / Bug:** `Csv` / `Csv-6`
- **Issue original:** https://issues.apache.org/jira/browse/CSV-111
- **Revisão `fixed` (`HEAD~1`):** `9f03b06a1ec8cb2cb64aec6068d2a6c1f663fbc9`
- **Commit `buggy` (`HEAD`):** `e9fc39d2ccadccab5f07d1c2a138455809dec465`
- **Mensagem do commit `fixed`:** `[CSV-111] CSVRecord.toMap() fails if row length shorter than header length.`
- **Estrato (`caller_density`):** `low` (1 chamadores recuperados)
- **Tipo de patch:** `deletion_only` (`+0` / `-2` linhas em 1 arquivo(s))
- **Sintoma nos `trigger_tests`:** `parsing_bounds_or_domain_exception` (1 teste(s))

## 2. Diff do Pull Request (`fixed -> buggy`)

```diff
diff --git a/src/main/java/org/apache/commons/csv/CSVRecord.java b/src/main/java/org/apache/commons/csv/CSVRecord.java
index ae7762d..7380d9f 100644
--- a/src/main/java/org/apache/commons/csv/CSVRecord.java
+++ b/src/main/java/org/apache/commons/csv/CSVRecord.java
@@ -179,9 +179,7 @@
     <M extends Map<String, String>> M putIn(final M map) {
         for (final Entry<String, Integer> entry : mapping.entrySet()) {
             final int col = entry.getValue().intValue();
-            if (col < values.length) {
                 map.put(entry.getKey(), values[col]);
-            }
         }
         return map;
     }
```

## 3. Análise Estática (CIA — profundidade 1)

- **Método(s) modificado(s):**
  - `org.apache.commons.csv.CSVRecord#putIn(java.util.Map)`
- **Chamadores recuperados (1, 100% `RESOLVED`):**
  - `org.apache.commons.csv.CSVRecord#toMap()`

## 4. Resultado C1 vs. C2 (Gemini 3.1 Pro — Pointwise)

| Dimensão | C1 (Diff-Only) | C2 (Diff + CIA) | Δ |
|---|---:|---:|---:|
| Detecção do Defeito | 2 / 2 | 2 / 2 | +0 |
| Consciência Interprocedural | 0 / 2 | 2 / 2 | +2 |
| Explicação Causal | 2 / 2 | 2 / 2 | +0 |
| Acionabilidade | 2 / 2 | 2 / 2 | +0 |
| Grounding / Não-Alucinação | 2 / 2 | 2 / 2 | +0 |
| **TOTAL** | **8 / 10** | **10 / 10** | **+2** |

- **Síntese do Juiz (C1):** The reviewer accurately detected the defect, explained the cause, and provided a correct fix. However, it missed the interprocedural impact on the caller method.
- **Síntese do Juiz (C2):** The reviewer accurately identified the defect, its root cause, the interprocedural impact on `toMap()`, and provided a clear and actionable solution without any hallucinations.

## 5. Artefatos Completos Nesta Pasta

- Diff e Oráculo: [`diff.patch`](diff.patch) | [`oracle.json`](oracle.json)
- Análise Estática (CIA): [`changed-methods.json`](changed-methods.json) | [`impacted-methods.json`](impacted-methods.json) | [`impact-context.txt`](impact-context.txt)
- Prompts enviados ao revisor (`gpt-oss:120b`): [`prompt-c1.txt`](prompt-c1.txt) | [`prompt-c2.txt`](prompt-c2.txt)
- Revisões geradas: [`review-c1.json`](review-c1.json) | [`review-c2.json`](review-c2.json)
- Julgamento pointwise (`gemini-3.1-pro-preview`): [`judge-c1.json`](judge-c1.json) | [`judge-c2.json`](judge-c2.json) | [`evaluation.md`](evaluation.md)
