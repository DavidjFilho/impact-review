# Estudo de Caso: `Gson-4` (Gson)

> **Vitória de C1 sob alto fan-in (10 → 9): exemplo transparente de leve dispersão em estrato high.**

## 1. Metadados e Oráculo (Defects4J)

- **Projeto / Bug:** `Gson` / `Gson-4`
- **Issue original:** https://github.com/google/gson/pull/773
- **Revisão `fixed` (`HEAD~1`):** `af68d70cd55826fa7149effd7397d64667ca264c`
- **Commit `buggy` (`HEAD`):** `ef061f22230aa3aad7523f0be64bde78ea51de78`
- **Mensagem do commit `fixed`:** `Merge pull request #773 from google/jw/rfc7159`
- **Estrato (`caller_density`):** `high` (10 chamadores recuperados)
- **Tipo de patch:** `mixed` (`+19` / `-9` linhas em 2 arquivo(s))
- **Sintoma nos `trigger_tests`:** `parsing_bounds_or_domain_exception` (3 teste(s))

## 2. Diff do Pull Request (`fixed -> buggy`)

```diff
diff --git a/gson/src/main/java/com/google/gson/stream/JsonReader.java b/gson/src/main/java/com/google/gson/stream/JsonReader.java
index 838355c..e3ad50e 100644
--- a/gson/src/main/java/com/google/gson/stream/JsonReader.java
+++ b/gson/src/main/java/com/google/gson/stream/JsonReader.java
@@ -571,6 +571,9 @@
       checkLenient();
       return peeked = PEEKED_SINGLE_QUOTED;
     case '"':
+      if (stackSize == 1) {
+        checkLenient();
+      }
       return peeked = PEEKED_DOUBLE_QUOTED;
     case '[':
       return peeked = PEEKED_BEGIN_ARRAY;
@@ -579,6 +582,9 @@
     default:
       pos--; // Don't consume the first character in a literal value.
     }
+    if (stackSize == 1) {
+      checkLenient();
+    }
 
     int result = peekKeyword();
     if (result != PEEKED_NONE) {
diff --git a/gson/src/main/java/com/google/gson/stream/JsonWriter.java b/gson/src/main/java/com/google/gson/stream/JsonWriter.java
index 9bf2d22..d76f7c1 100644
--- a/gson/src/main/java/com/google/gson/stream/JsonWriter.java
+++ b/gson/src/main/java/com/google/gson/stream/JsonWriter.java
@@ -322,7 +322,7 @@
    * bracket.
    */
   private JsonWriter open(int empty, String openBracket) throws IOException {
-    beforeValue();
+    beforeValue(true);
     push(empty);
     out.write(openBracket);
     return this;
@@ -415,7 +415,7 @@
       return nullValue();
     }
     writeDeferredName();
-    beforeValue();
+    beforeValue(false);
     string(value);
     return this;
   }
@@ -432,7 +432,7 @@
       return nullValue();
     }
     writeDeferredName();
-    beforeValue();
+    beforeValue(false);
     out.append(value);
     return this;
   }
@@ -451,7 +451,7 @@
         return this; // skip the name and the value
       }
     }
-    beforeValue();
+    beforeValue(false);
     out.write("null");
     return this;
   }
@@ -463,7 +463,7 @@
    */
   public JsonWriter value(boolean value) throws IOException {
     writeDeferredName();
-    beforeValue();
+    beforeValue(false);
     out.write(value ? "true" : "false");
     return this;
   }
@@ -480,7 +480,7 @@
       throw new IllegalArgumentException("Numeric values must be finite, but was " + value);
     }
     writeDeferredName();
-    beforeValue();
+    beforeValue(false);
     out.append(Double.toString(value));
     return this;
   }
@@ -492,7 +492,7 @@
    */
   public JsonWriter value(long value) throws IOException {
     writeDeferredName();
-    beforeValue();
+    beforeValue(false);
     out.write(Long.toString(value));
     return this;
   }
@@ -515,7 +515,7 @@
         && (string.equals("-Infinity") || string.equals("Infinity") || string.equals("NaN"))) {
       throw new IllegalArgumentException("Numeric values must be finite, but was " + value);
     }
-    beforeValue();
+    beforeValue(false);
     out.append(string);
     return this;
   }
@@ -610,7 +610,7 @@
    * closing bracket or another element.
    */
   @SuppressWarnings("fallthrough")
-  private void beforeValue() throws IOException {
+  private void beforeValue(boolean root) throws IOException {
     switch (peek()) {
     case NONEMPTY_DOCUMENT:
       if (!lenient) {
@@ -619,6 +619,10 @@
       }
       // fall-through
     case EMPTY_DOCUMENT: // first in document
+      if (!lenient && !root) {
+        throw new IllegalStateException(
+            "JSON must start with an array or an object.");
+      }
       replaceTop(NONEMPTY_DOCUMENT);
       break;
```

## 3. Análise Estática (CIA — profundidade 1)

- **Método(s) modificado(s):**
  - `com.google.gson.stream.JsonReader#doPeek()`
  - `com.google.gson.stream.JsonWriter#open(int,java.lang.String)`
  - `com.google.gson.stream.JsonWriter#value(java.lang.String)`
  - `com.google.gson.stream.JsonWriter#jsonValue(java.lang.String)`
  - `com.google.gson.stream.JsonWriter#nullValue()`
  - `com.google.gson.stream.JsonWriter#value(boolean)`
  - `com.google.gson.stream.JsonWriter#value(double)`
  - `com.google.gson.stream.JsonWriter#value(long)`
  - `com.google.gson.stream.JsonWriter#value(java.lang.Number)`
  - `com.google.gson.stream.JsonWriter#beforeValue(boolean)`
- **Chamadores recuperados (10, 100% `RESOLVED`):**
  - `com.google.gson.stream.JsonReader#beginArray()`
  - `com.google.gson.stream.JsonReader#endArray()`
  - `com.google.gson.stream.JsonReader#beginObject()`
  - `com.google.gson.stream.JsonReader#endObject()`
  - `com.google.gson.stream.JsonReader#hasNext()`
  - `com.google.gson.stream.JsonReader#peek()`
  - `com.google.gson.stream.JsonReader#nextName()`
  - `com.google.gson.stream.JsonReader#nextString()`
  - `com.google.gson.stream.JsonReader#nextBoolean()`
  - `com.google.gson.stream.JsonReader#nextNull()`

## 4. Resultado C1 vs. C2 (Gemini 3.1 Pro — Pointwise)

| Dimensão | C1 (Diff-Only) | C2 (Diff + CIA) | Δ |
|---|---:|---:|---:|
| Detecção do Defeito | 2 / 2 | 2 / 2 | +0 |
| Consciência Interprocedural | 2 / 2 | 1 / 2 | -1 |
| Explicação Causal | 2 / 2 | 2 / 2 | +0 |
| Acionabilidade | 2 / 2 | 2 / 2 | +0 |
| Grounding / Não-Alucinação | 2 / 2 | 2 / 2 | +0 |
| **TOTAL** | **10 / 10** | **9 / 10** | **-1** |

- **Síntese do Juiz (C1):** The reviewer accurately identified the regression introduced by the strict RFC 7159 enforcement for top-level primitives in both JsonReader and JsonWriter. The causal explanation is precise, the interprocedural impact is well-understood, and the suggestions are actionable and grounded.
- **Síntese do Juiz (C2):** The reviewer accurately detected the defect introduced in JsonReader, provided a strong causal explanation, and offered a highly actionable fix. The interprocedural impact awareness was good but lacked explicit naming of impacted caller methods.

## 5. Artefatos Completos Nesta Pasta

- Diff e Oráculo: [`diff.patch`](diff.patch) | [`oracle.json`](oracle.json)
- Análise Estática (CIA): [`changed-methods.json`](changed-methods.json) | [`impacted-methods.json`](impacted-methods.json) | [`impact-context.txt`](impact-context.txt)
- Prompts enviados ao revisor (`gpt-oss:120b`): [`prompt-c1.txt`](prompt-c1.txt) | [`prompt-c2.txt`](prompt-c2.txt)
- Revisões geradas: [`review-c1.json`](review-c1.json) | [`review-c2.json`](review-c2.json)
- Julgamento pointwise (`gemini-3.1-pro-preview`): [`judge-c1.json`](judge-c1.json) | [`judge-c2.json`](judge-c2.json) | [`evaluation.md`](evaluation.md)
