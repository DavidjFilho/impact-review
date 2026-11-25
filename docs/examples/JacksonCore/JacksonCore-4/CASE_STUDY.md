# Estudo de Caso: `JacksonCore-4` (JacksonCore)

> **Estrato low (8 → 10): 1 chamador direto expõe o impacto do redimensionamento de TextBuffer.**

## 1. Metadados e Oráculo (Defects4J)

- **Projeto / Bug:** `JacksonCore` / `JacksonCore-4`
- **Issue original:** https://github.com/FasterXML/jackson-core/issues/152
- **Revisão `fixed` (`HEAD~1`):** `3baa7d6742f7460bfb0af8edf48bf1575658109a`
- **Commit `buggy` (`HEAD`):** `7955bf0048dc8da152eeef9eb520998d11c89218`
- **Mensagem do commit `fixed`:** `Fix #152`
- **Estrato (`caller_density`):** `low` (1 chamadores recuperados)
- **Tipo de patch:** `mixed` (`+1` / `-4` linhas em 1 arquivo(s))
- **Sintoma nos `trigger_tests`:** `assertion_value_mismatch` (1 teste(s))

## 2. Diff do Pull Request (`fixed -> buggy`)

```diff
diff --git a/src/main/java/com/fasterxml/jackson/core/util/TextBuffer.java b/src/main/java/com/fasterxml/jackson/core/util/TextBuffer.java
index a677376..f97a083 100644
--- a/src/main/java/com/fasterxml/jackson/core/util/TextBuffer.java
+++ b/src/main/java/com/fasterxml/jackson/core/util/TextBuffer.java
@@ -582,11 +582,8 @@
         final char[] curr = _currentSegment;
         // Let's grow by 50% by default
         final int len = curr.length;
-        int newLen = len + (len >> 1);
         // but above intended maximum, slow to increase by 25%
-        if (newLen > MAX_SEGMENT_LEN) {
-            newLen = len + (len >> 2);
-        }
+        int newLen = (len == MAX_SEGMENT_LEN) ? (MAX_SEGMENT_LEN+1) : Math.min(MAX_SEGMENT_LEN, len + (len >> 1));
         return (_currentSegment = Arrays.copyOf(curr, newLen));
     }
```

## 3. Análise Estática (CIA — profundidade 1)

- **Método(s) modificado(s):**
  - `com.fasterxml.jackson.core.util.TextBuffer#expandCurrentSegment()`
- **Chamadores recuperados (1, 100% `RESOLVED`):**
  - `com.fasterxml.jackson.core.json.UTF8StreamJsonParser#addName(int[],int,int)`

## 4. Resultado C1 vs. C2 (Gemini 3.1 Pro — Pointwise)

| Dimensão | C1 (Diff-Only) | C2 (Diff + CIA) | Δ |
|---|---:|---:|---:|
| Detecção do Defeito | 2 / 2 | 2 / 2 | +0 |
| Consciência Interprocedural | 0 / 2 | 2 / 2 | +2 |
| Explicação Causal | 2 / 2 | 2 / 2 | +0 |
| Acionabilidade | 2 / 2 | 2 / 2 | +0 |
| Grounding / Não-Alucinação | 2 / 2 | 2 / 2 | +0 |
| **TOTAL** | **8 / 10** | **10 / 10** | **+2** |

- **Síntese do Juiz (C1):** The reviewer accurately detected the defect, provided a rigorous causal explanation, and offered a highly actionable fix. However, it lacked interprocedural impact awareness, focusing solely on the local method.
- **Síntese do Juiz (C2):** The reviewer accurately detected the defect, provided a precise causal explanation of how the buffer shrinks instead of growing, correctly identified the interprocedural impact on `UTF8StreamJsonParser.addName`, and offered a highly actionable and correct fix. The review is perfectly grounded and free of hallucinations.

## 5. Artefatos Completos Nesta Pasta

- Diff e Oráculo: [`diff.patch`](diff.patch) | [`oracle.json`](oracle.json)
- Análise Estática (CIA): [`changed-methods.json`](changed-methods.json) | [`impacted-methods.json`](impacted-methods.json) | [`impact-context.txt`](impact-context.txt)
- Prompts enviados ao revisor (`gpt-oss:120b`): [`prompt-c1.txt`](prompt-c1.txt) | [`prompt-c2.txt`](prompt-c2.txt)
- Revisões geradas: [`review-c1.json`](review-c1.json) | [`review-c2.json`](review-c2.json)
- Julgamento pointwise (`gemini-3.1-pro-preview`): [`judge-c1.json`](judge-c1.json) | [`judge-c2.json`](judge-c2.json) | [`evaluation.md`](evaluation.md)
