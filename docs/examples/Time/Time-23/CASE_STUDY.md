# Estudo de Caso: `Time-23` (Time)

> **Maior ganho em Time (7 → 10, estrato low): estrutura histórica JodaTime/ + ganho em Grounding e Interprocedural.**

## 1. Metadados e Oráculo (Defects4J)

- **Projeto / Bug:** `Time` / `Time-23`
- **Issue original:** https://sourceforge.net/p/joda-time/bugs/112
- **Revisão `fixed` (`HEAD~1`):** `14dedcbc04682c1b1b6c5ebe91bc930b79eeb572`
- **Commit `buggy` (`HEAD`):** `809ac395cebb843d52fb4d63ef020f9f0ba528bb`
- **Mensagem do commit `fixed`:** `DateTimeZone.forTimeZone [3216471]`
- **Estrato (`caller_density`):** `low` (1 chamadores recuperados)
- **Tipo de patch:** `mixed` (`+8` / `-9` linhas em 1 arquivo(s))
- **Sintoma nos `trigger_tests`:** `other` (1 teste(s))

## 2. Diff do Pull Request (`fixed -> buggy`)

```diff
diff --git a/JodaTime/src/main/java/org/joda/time/DateTimeZone.java b/JodaTime/src/main/java/org/joda/time/DateTimeZone.java
index 855cad0..5d89e34 100644
--- a/JodaTime/src/main/java/org/joda/time/DateTimeZone.java
+++ b/JodaTime/src/main/java/org/joda/time/DateTimeZone.java
@@ -561,11 +561,6 @@
             // Backwards compatibility with TimeZone.
             map = new HashMap<String, String>();
             map.put("GMT", "UTC");
-            map.put("WET", "WET");
-            map.put("CET", "CET");
-            map.put("MET", "CET");
-            map.put("ECT", "CET");
-            map.put("EET", "EET");
             map.put("MIT", "Pacific/Apia");
             map.put("HST", "Pacific/Honolulu");  // JDK 1.1 compatible
             map.put("AST", "America/Anchorage");
@@ -574,19 +569,23 @@
             map.put("PNT", "America/Phoenix");
             map.put("CST", "America/Chicago");
             map.put("EST", "America/New_York");  // JDK 1.1 compatible
-            map.put("IET", "America/Indiana/Indianapolis");
+            map.put("IET", "America/Indianapolis");
             map.put("PRT", "America/Puerto_Rico");
             map.put("CNT", "America/St_Johns");
-            map.put("AGT", "America/Argentina/Buenos_Aires");
+            map.put("AGT", "America/Buenos_Aires");
             map.put("BET", "America/Sao_Paulo");
+            map.put("WET", "Europe/London");
+            map.put("ECT", "Europe/Paris");
             map.put("ART", "Africa/Cairo");
             map.put("CAT", "Africa/Harare");
+            map.put("EET", "Europe/Bucharest");
             map.put("EAT", "Africa/Addis_Ababa");
+            map.put("MET", "Asia/Tehran");
             map.put("NET", "Asia/Yerevan");
             map.put("PLT", "Asia/Karachi");
-            map.put("IST", "Asia/Kolkata");
+            map.put("IST", "Asia/Calcutta");
             map.put("BST", "Asia/Dhaka");
-            map.put("VST", "Asia/Ho_Chi_Minh");
+            map.put("VST", "Asia/Saigon");
             map.put("CTT", "Asia/Shanghai");
             map.put("JST", "Asia/Tokyo");
             map.put("ACT", "Australia/Darwin");
```

## 3. Análise Estática (CIA — profundidade 1)

- **Método(s) modificado(s):**
  - `org.joda.time.DateTimeZone#getConvertedId(java.lang.String)`
- **Chamadores recuperados (1, 100% `RESOLVED`):**
  - `org.joda.time.DateTimeZone#forTimeZone(java.util.TimeZone)`

## 4. Resultado C1 vs. C2 (Gemini 3.1 Pro — Pointwise)

| Dimensão | C1 (Diff-Only) | C2 (Diff + CIA) | Δ |
|---|---:|---:|---:|
| Detecção do Defeito | 2 / 2 | 2 / 2 | +0 |
| Consciência Interprocedural | 1 / 2 | 2 / 2 | +1 |
| Explicação Causal | 2 / 2 | 2 / 2 | +0 |
| Acionabilidade | 1 / 2 | 2 / 2 | +1 |
| Grounding / Não-Alucinação | 1 / 2 | 2 / 2 | +1 |
| **TOTAL** | **7 / 10** | **10 / 10** | **+3** |

- **Síntese do Juiz (C1):** The reviewer successfully detected the defect regarding the incorrect time zone mappings (e.g., WET, MET) and provided a good causal explanation. However, the interprocedural impact was generic, the suggested fix contained some contradictions (suggesting the buggy mappings as one option), and there was a minor hallucination regarding the related method name.
- **Síntese do Juiz (C2):** The reviewer accurately detected the defect introduced by the incorrect time zone mappings, correctly identified the interprocedural impact on `forTimeZone`, provided a clear causal explanation, and offered actionable suggestions to fix the issue without any hallucinations.

## 5. Artefatos Completos Nesta Pasta

- Diff e Oráculo: [`diff.patch`](diff.patch) | [`oracle.json`](oracle.json)
- Análise Estática (CIA): [`changed-methods.json`](changed-methods.json) | [`impacted-methods.json`](impacted-methods.json) | [`impact-context.txt`](impact-context.txt)
- Prompts enviados ao revisor (`gpt-oss:120b`): [`prompt-c1.txt`](prompt-c1.txt) | [`prompt-c2.txt`](prompt-c2.txt)
- Revisões geradas: [`review-c1.json`](review-c1.json) | [`review-c2.json`](review-c2.json)
- Julgamento pointwise (`gemini-3.1-pro-preview`): [`judge-c1.json`](judge-c1.json) | [`judge-c2.json`](judge-c2.json) | [`evaluation.md`](evaluation.md)
