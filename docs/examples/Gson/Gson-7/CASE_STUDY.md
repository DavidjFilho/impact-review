# Estudo de Caso: `Gson-7` (Gson)

> **Estrato high no teto de 10 chamadores (8 → 10): ganho sustentado mesmo sob alto fan-in.**

## 1. Metadados e Oráculo (Defects4J)

- **Projeto / Bug:** `Gson` / `Gson-7`
- **Issue original:** https://github.com/google/gson/issues/604
- **Revisão `fixed` (`HEAD~1`):** `2b08c88c09d14e0b1a68a982bab0bb18206df76b`
- **Commit `buggy` (`HEAD`):** `380f9124eb2737c15604bbaab051ea964af44749`
- **Mensagem do commit `fixed`:** `Merge pull request #809 from sgbrown/unquoted_integer_issue604_issue524`
- **Estrato (`caller_density`):** `high` (10 chamadores recuperados)
- **Tipo de patch:** `mixed` (`+2` / `-10` linhas em 1 arquivo(s))
- **Sintoma nos `trigger_tests`:** `parsing_bounds_or_domain_exception` (3 teste(s))

## 2. Diff do Pull Request (`fixed -> buggy`)

```diff
diff --git a/gson/src/main/java/com/google/gson/stream/JsonReader.java b/gson/src/main/java/com/google/gson/stream/JsonReader.java
index 7a5e9cb..d375ba1 100644
--- a/gson/src/main/java/com/google/gson/stream/JsonReader.java
+++ b/gson/src/main/java/com/google/gson/stream/JsonReader.java
@@ -951,12 +951,8 @@
     if (p == PEEKED_NUMBER) {
       peekedString = new String(buffer, pos, peekedNumberLength);
       pos += peekedNumberLength;
-    } else if (p == PEEKED_SINGLE_QUOTED || p == PEEKED_DOUBLE_QUOTED || p == PEEKED_UNQUOTED) {
-      if (p == PEEKED_UNQUOTED) {
-        peekedString = nextUnquotedValue();
-      } else {
+    } else if (p == PEEKED_SINGLE_QUOTED || p == PEEKED_DOUBLE_QUOTED) {
         peekedString = nextQuotedValue(p == PEEKED_SINGLE_QUOTED ? '\'' : '"');
-      }
       try {
         long result = Long.parseLong(peekedString);
         peeked = PEEKED_NONE;
@@ -1183,12 +1179,8 @@
     if (p == PEEKED_NUMBER) {
       peekedString = new String(buffer, pos, peekedNumberLength);
       pos += peekedNumberLength;
-    } else if (p == PEEKED_SINGLE_QUOTED || p == PEEKED_DOUBLE_QUOTED || p == PEEKED_UNQUOTED) {
-      if (p == PEEKED_UNQUOTED) {
-        peekedString = nextUnquotedValue();
-      } else {
+    } else if (p == PEEKED_SINGLE_QUOTED || p == PEEKED_DOUBLE_QUOTED) {
         peekedString = nextQuotedValue(p == PEEKED_SINGLE_QUOTED ? '\'' : '"');
-      }
       try {
         result = Integer.parseInt(peekedString);
         peeked = PEEKED_NONE;
```

## 3. Análise Estática (CIA — profundidade 1)

- **Método(s) modificado(s):**
  - `com.google.gson.stream.JsonReader#nextLong()`
  - `com.google.gson.stream.JsonReader#nextInt()`
- **Chamadores recuperados (10, 100% `RESOLVED`):**
  - `com.google.gson.Gson.Anonymous6#read(com.google.gson.stream.JsonReader)`
  - `com.google.gson.internal.bind.TypeAdapters.Anonymous11#read(com.google.gson.stream.JsonReader)`
  - `com.google.gson.metrics.BagOfPrimitivesDeserializationBenchmark#timeBagOfPrimitivesStreaming(int)`
  - `com.google.gson.metrics.BagOfPrimitivesDeserializationBenchmark#timeBagOfPrimitivesReflectionStreaming(int)`
  - `com.google.gson.metrics.CollectionsDeserializationBenchmark#timeCollectionsStreaming(int)`
  - `com.google.gson.metrics.CollectionsDeserializationBenchmark#timeCollectionsReflectionStreaming(int)`
  - `com.google.gson.metrics.ParseBenchmark.GsonStreamParser#readToken(com.google.gson.stream.JsonReader)`
  - `com.google.gson.internal.bind.TypeAdapters.Anonymous2#read(com.google.gson.stream.JsonReader)`
  - `com.google.gson.internal.bind.TypeAdapters.Anonymous5#read(com.google.gson.stream.JsonReader)`
  - `com.google.gson.internal.bind.TypeAdapters.Anonymous6#read(com.google.gson.stream.JsonReader)`

## 4. Resultado C1 vs. C2 (Gemini 3.1 Pro — Pointwise)

| Dimensão | C1 (Diff-Only) | C2 (Diff + CIA) | Δ |
|---|---:|---:|---:|
| Detecção do Defeito | 2 / 2 | 2 / 2 | +0 |
| Consciência Interprocedural | 0 / 2 | 2 / 2 | +2 |
| Explicação Causal | 2 / 2 | 2 / 2 | +0 |
| Acionabilidade | 2 / 2 | 2 / 2 | +0 |
| Grounding / Não-Alucinação | 2 / 2 | 2 / 2 | +0 |
| **TOTAL** | **8 / 10** | **10 / 10** | **+2** |

- **Síntese do Juiz (C1):** The reviewer accurately detected the defect, explained the causal mechanism, and provided actionable suggestions to restore the correct behavior. However, it lacked awareness of interprocedural impacts.
- **Síntese do Juiz (C2):** The reviewer accurately identified the defect introduced by the removal of PEEKED_UNQUOTED handling, explained the causal mechanism, recognized the interprocedural impact on Gson and TypeAdapters, and provided actionable and grounded suggestions to restore the correct behavior.

## 5. Artefatos Completos Nesta Pasta

- Diff e Oráculo: [`diff.patch`](diff.patch) | [`oracle.json`](oracle.json)
- Análise Estática (CIA): [`changed-methods.json`](changed-methods.json) | [`impacted-methods.json`](impacted-methods.json) | [`impact-context.txt`](impact-context.txt)
- Prompts enviados ao revisor (`gpt-oss:120b`): [`prompt-c1.txt`](prompt-c1.txt) | [`prompt-c2.txt`](prompt-c2.txt)
- Revisões geradas: [`review-c1.json`](review-c1.json) | [`review-c2.json`](review-c2.json)
- Julgamento pointwise (`gemini-3.1-pro-preview`): [`judge-c1.json`](judge-c1.json) | [`judge-c2.json`](judge-c2.json) | [`evaluation.md`](evaluation.md)
