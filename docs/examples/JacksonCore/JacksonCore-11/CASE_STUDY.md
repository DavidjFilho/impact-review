# Estudo de Caso: `JacksonCore-11` (JacksonCore)

> **Estrato medium (8 → 10): 4 chamadores ilustram o impacto na realocação da tabela de símbolos.**

## 1. Metadados e Oráculo (Defects4J)

- **Projeto / Bug:** `JacksonCore` / `JacksonCore-11`
- **Issue original:** https://github.com/FasterXML/jackson-core/issues/216
- **Revisão `fixed` (`HEAD~1`):** `be4386724ff18232aff492cb9145288df86ea61c`
- **Commit `buggy` (`HEAD`):** `7831685ee470344ee3f910f2f4fd3c5d520259f6`
- **Mensagem do commit `fixed`:** `Fix #216: need to retain or recalculate need for rehashing (chose to recalc when unsharing)`
- **Estrato (`caller_density`):** `medium` (4 chamadores recuperados)
- **Tipo de patch:** `deletion_only` (`+0` / `-1` linhas em 1 arquivo(s))
- **Sintoma nos `trigger_tests`:** `parsing_bounds_or_domain_exception` (1 teste(s))

## 2. Diff do Pull Request (`fixed -> buggy`)

```diff
diff --git a/src/main/java/com/fasterxml/jackson/core/sym/ByteQuadsCanonicalizer.java b/src/main/java/com/fasterxml/jackson/core/sym/ByteQuadsCanonicalizer.java
index d9e6c4f..f19acc7 100644
--- a/src/main/java/com/fasterxml/jackson/core/sym/ByteQuadsCanonicalizer.java
+++ b/src/main/java/com/fasterxml/jackson/core/sym/ByteQuadsCanonicalizer.java
@@ -879,7 +879,6 @@
             _hashShared = false;
             // 09-Sep-2015, tatu: As per [jackson-core#216], also need to ensure
             //    we rehash as needed, as need-rehash flag is not copied from parent
-            _verifyNeedForRehash();
         }
         if (_needRehash) {
             rehash();
```

## 3. Análise Estática (CIA — profundidade 1)

- **Método(s) modificado(s):**
  - `com.fasterxml.jackson.core.sym.ByteQuadsCanonicalizer#_verifySharing()`
- **Chamadores recuperados (4, 100% `RESOLVED`):**
  - `com.fasterxml.jackson.core.sym.ByteQuadsCanonicalizer#addName(java.lang.String,int)`
  - `com.fasterxml.jackson.core.sym.ByteQuadsCanonicalizer#addName(java.lang.String,int,int)`
  - `com.fasterxml.jackson.core.sym.ByteQuadsCanonicalizer#addName(java.lang.String,int,int,int)`
  - `com.fasterxml.jackson.core.sym.ByteQuadsCanonicalizer#addName(java.lang.String,int[],int)`

## 4. Resultado C1 vs. C2 (Gemini 3.1 Pro — Pointwise)

| Dimensão | C1 (Diff-Only) | C2 (Diff + CIA) | Δ |
|---|---:|---:|---:|
| Detecção do Defeito | 2 / 2 | 2 / 2 | +0 |
| Consciência Interprocedural | 0 / 2 | 2 / 2 | +2 |
| Explicação Causal | 2 / 2 | 2 / 2 | +0 |
| Acionabilidade | 2 / 2 | 2 / 2 | +0 |
| Grounding / Não-Alucinação | 2 / 2 | 2 / 2 | +0 |
| **TOTAL** | **8 / 10** | **10 / 10** | **+2** |

- **Síntese do Juiz (C1):** O revisor detectou com precisão o defeito, explicou a causa raiz e forneceu a correção exata. No entanto, falhou em identificar o impacto interprocedural nos métodos chamadores e a exceção resultante.
- **Síntese do Juiz (C2):** The reviewer provided an excellent, highly accurate, and actionable review. It correctly identified the root cause of the defect, explained the interprocedural impact on the `addName` methods, provided a rigorous causal explanation leading to the `IndexOutOfBoundsException`, and suggested the exact fix required, all without any hallucinations.

## 5. Artefatos Completos Nesta Pasta

- Diff e Oráculo: [`diff.patch`](diff.patch) | [`oracle.json`](oracle.json)
- Análise Estática (CIA): [`changed-methods.json`](changed-methods.json) | [`impacted-methods.json`](impacted-methods.json) | [`impact-context.txt`](impact-context.txt)
- Prompts enviados ao revisor (`gpt-oss:120b`): [`prompt-c1.txt`](prompt-c1.txt) | [`prompt-c2.txt`](prompt-c2.txt)
- Revisões geradas: [`review-c1.json`](review-c1.json) | [`review-c2.json`](review-c2.json)
- Julgamento pointwise (`gemini-3.1-pro-preview`): [`judge-c1.json`](judge-c1.json) | [`judge-c2.json`](judge-c2.json) | [`evaluation.md`](evaluation.md)
