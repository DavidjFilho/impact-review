# Estudo de Caso: `JacksonCore-22` (JacksonCore)

> **Vitória de C1 em estrato medium (9 → 8): exemplo transparente de regressão leve em C2.**

## 1. Metadados e Oráculo (Defects4J)

- **Projeto / Bug:** `JacksonCore` / `JacksonCore-22`
- **Issue original:** https://github.com/FasterXML/jackson-core/issues/208
- **Revisão `fixed` (`HEAD~1`):** `6feec20c842586056aa5b19c402b26be08c88ca3`
- **Commit `buggy` (`HEAD`):** `2807118cc1c9aaf80d498856af48d3cd151da881`
- **Mensagem do commit `fixed`:** `Fix #208: FilteringParserDelegate match count support`
- **Estrato (`caller_density`):** `medium` (2 chamadores recuperados)
- **Tipo de patch:** `mixed` (`+3` / `-16` linhas em 1 arquivo(s))
- **Sintoma nos `trigger_tests`:** `assertion_value_mismatch` (12 teste(s))

## 2. Diff do Pull Request (`fixed -> buggy`)

```diff
diff --git a/src/main/java/com/fasterxml/jackson/core/filter/FilteringParserDelegate.java b/src/main/java/com/fasterxml/jackson/core/filter/FilteringParserDelegate.java
index 4459e7f..4dc7c9a 100644
--- a/src/main/java/com/fasterxml/jackson/core/filter/FilteringParserDelegate.java
+++ b/src/main/java/com/fasterxml/jackson/core/filter/FilteringParserDelegate.java
@@ -414,7 +414,7 @@
                 }
                 _itemFilter = f;
                 if (f == TokenFilter.INCLUDE_ALL) {
-                    if (_verifyAllowedMatches() && _includePath) {
+                    if (_includePath) {
                         return (_currToken = t);
                     }
                 }
@@ -437,9 +437,7 @@
                 f = _headContext.checkValue(f);
                 if ((f == TokenFilter.INCLUDE_ALL)
                         || ((f != null) && f.includeValue(delegate))) {
-                    if (_verifyAllowedMatches()) {
                         return (_currToken = t);
-                    }
                 }
             }
             // Otherwise not included (leaves must be explicitly included)
@@ -574,7 +572,7 @@
                     }
                     _itemFilter = f;
                     if (f == TokenFilter.INCLUDE_ALL) {
-                        if (_verifyAllowedMatches() && _includePath) {
+                        if (_includePath) {
                             return (_currToken = t);
                         }
 //                        if (_includeImmediateParent) { ...
@@ -599,9 +597,7 @@
                     f = _headContext.checkValue(f);
                     if ((f == TokenFilter.INCLUDE_ALL)
                             || ((f != null) && f.includeValue(delegate))) {
-                        if (_verifyAllowedMatches()) {
                             return (_currToken = t);
-                        }
                     }
                 }
                 // Otherwise not included (leaves must be explicitly included)
@@ -718,7 +714,7 @@
                         continue main_loop;
                     }
                     _itemFilter = f;
-                    if (f == TokenFilter.INCLUDE_ALL && _verifyAllowedMatches()) {
+                    if (f == TokenFilter.INCLUDE_ALL) {
                         return _nextBuffered(buffRoot);
                     }
                 }
@@ -733,9 +729,7 @@
                     f = _headContext.checkValue(f);
                     if ((f == TokenFilter.INCLUDE_ALL)
                             || ((f != null) && f.includeValue(delegate))) {
-                        if (_verifyAllowedMatches()) {
                             return _nextBuffered(buffRoot);
-                        }
                     }
                 }
                 // Otherwise not included (leaves must be explicitly included)
@@ -774,13 +768,6 @@
         }
     }
 
-    private final boolean _verifyAllowedMatches() throws IOException {
-        if (_matchCount == 0 || _allowMultipleMatches) {
-            ++_matchCount;
-            return true;
-        }
-        return false;
-    }
 
     @Override
     public JsonToken nextValue() throws IOException {
```

## 3. Análise Estática (CIA — profundidade 1)

- **Método(s) modificado(s):**
  - `com.fasterxml.jackson.core.filter.FilteringParserDelegate#nextToken()`
  - `com.fasterxml.jackson.core.filter.FilteringParserDelegate#_nextToken2()`
  - `com.fasterxml.jackson.core.filter.FilteringParserDelegate#_nextTokenWithBuffering(com.fasterxml.jackson.core.filter.TokenFilterContext)`
- **Chamadores recuperados (2, 100% `RESOLVED`):**
  - `com.fasterxml.jackson.core.filter.FilteringParserDelegate#nextValue()`
  - `com.fasterxml.jackson.core.filter.FilteringParserDelegate#skipChildren()`

## 4. Resultado C1 vs. C2 (Gemini 3.1 Pro — Pointwise)

| Dimensão | C1 (Diff-Only) | C2 (Diff + CIA) | Δ |
|---|---:|---:|---:|
| Detecção do Defeito | 2 / 2 | 2 / 2 | +0 |
| Consciência Interprocedural | 1 / 2 | 0 / 2 | -1 |
| Explicação Causal | 2 / 2 | 2 / 2 | +0 |
| Acionabilidade | 2 / 2 | 2 / 2 | +0 |
| Grounding / Não-Alucinação | 2 / 2 | 2 / 2 | +0 |
| **TOTAL** | **9 / 10** | **8 / 10** | **-1** |

- **Síntese do Juiz (C1):** The reviewer accurately detected the defect, provided a strong causal explanation, and offered highly actionable suggestions. However, the interprocedural impact awareness was somewhat generic, missing explicit connections to specific impacted callers.
- **Síntese do Juiz (C2):** The reviewer accurately detected the defect, provided a strong causal explanation, and offered highly actionable suggestions to fix the issue. However, the review lacked awareness of interprocedural impacts outside the modified class.

## 5. Artefatos Completos Nesta Pasta

- Diff e Oráculo: [`diff.patch`](diff.patch) | [`oracle.json`](oracle.json)
- Análise Estática (CIA): [`changed-methods.json`](changed-methods.json) | [`impacted-methods.json`](impacted-methods.json) | [`impact-context.txt`](impact-context.txt)
- Prompts enviados ao revisor (`gpt-oss:120b`): [`prompt-c1.txt`](prompt-c1.txt) | [`prompt-c2.txt`](prompt-c2.txt)
- Revisões geradas: [`review-c1.json`](review-c1.json) | [`review-c2.json`](review-c2.json)
- Julgamento pointwise (`gemini-3.1-pro-preview`): [`judge-c1.json`](judge-c1.json) | [`judge-c2.json`](judge-c2.json) | [`evaluation.md`](evaluation.md)
