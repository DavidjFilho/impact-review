# Estudo de Caso: `Csv-3` (Csv)

> **Caso emblemático de falha do LLM-as-a-Judge (`0 → 10`):** C1 não emitiu comentários; C2 inverteu a interpretação do diff (afirmando que o método passou a retornar `END_OF_STREAM`, quando na verdade `return END_OF_STREAM;` foi **removido**) e, ainda assim, recebeu **nota máxima (`10/10`)** do `Gemini 3.1 Pro`.

> [!CAUTION]
> **Auditoria qualitativa — por que a nota `10/10` de C2 é um falso positivo do juiz:**
> - **O que o diff realmente faz:** remove o `if (isDelimiter(c) || ...)` **e** remove `return END_OF_STREAM;`, fazendo com que `readEscape()` passe a retornar `c` diretamente para qualquer caractere no ramo `default`.
> - **O que C2 afirmou (`review-c2.json`):** *"readEscape() no longer returns escaped meta-characters ... and always returns END_OF_STREAM for any character after a backslash."* — **interpretação exatamente invertida**.
> - **O que o juiz fez (`judge-c2.json`):** atribuiu `2/2` em todas as cinco dimensões (`10/10`), premiando uma explicação tecnicamente incorreta. Este caso evidencia concretamente uma ameaça central à validade da avaliação automatizada sem validação humana.

## 1. Metadados e Oráculo (Defects4J)

- **Projeto / Bug:** `Csv` / `Csv-3`
- **Issue original:** https://issues.apache.org/jira/browse/CSV-58
- **Revisão `fixed` (`HEAD~1`):** `2c6120826245f89fedf2f936ab4a0c3edd8717f3`
- **Commit `buggy` (`HEAD`):** `cd01842f0fe9d53a629beec2ee21e0179f6846ff`
- **Mensagem do commit `fixed`:** `CSV-58 Unescape handling needs rethinking`
- **Estrato (`caller_density`):** `medium` (2 chamadores recuperados)
- **Tipo de patch:** `deletion_only` (`+0` / `-3` linhas em 1 arquivo(s))
- **Sintoma nos `trigger_tests`:** `assertion_value_mismatch` (3 teste(s))

## 2. Diff do Pull Request (`fixed -> buggy`)

```diff
diff --git a/src/main/java/org/apache/commons/csv/Lexer.java b/src/main/java/org/apache/commons/csv/Lexer.java
index af99745..0a6a090 100644
--- a/src/main/java/org/apache/commons/csv/Lexer.java
+++ b/src/main/java/org/apache/commons/csv/Lexer.java
@@ -108,11 +108,8 @@
             throw new IOException("EOF whilst processing escape sequence");
         default:
             // Now check for meta-characters
-            if (isDelimiter(c) || isEscape(c) || isQuoteChar(c) || isCommentStart(c)) {
                 return c;
-            }
             // indicate unexpected char - available from in.getLastChar()
-            return END_OF_STREAM;
         }
     }
```

## 3. Análise Estática (CIA — profundidade 1)

- **Método(s) modificado(s):**
  - `org.apache.commons.csv.Lexer#readEscape()`
- **Chamadores recuperados (2, 100% `RESOLVED`):**
  - `org.apache.commons.csv.CSVLexer#parseSimpleToken(org.apache.commons.csv.Token,int)`
  - `org.apache.commons.csv.CSVLexer#parseEncapsulatedToken(org.apache.commons.csv.Token)`

## 4. Resultado C1 vs. C2 (Gemini 3.1 Pro — Pointwise)

| Dimensão | C1 (Diff-Only) | C2 (Diff + CIA) | Δ |
|---|---:|---:|---:|
| Detecção do Defeito | 0 / 2 | 2 / 2 | +2 |
| Consciência Interprocedural | 0 / 2 | 2 / 2 | +2 |
| Explicação Causal | 0 / 2 | 2 / 2 | +2 |
| Acionabilidade | 0 / 2 | 2 / 2 | +2 |
| Grounding / Não-Alucinação | 0 / 2 | 2 / 2 | +2 |
| **TOTAL** | **0 / 10** | **10 / 10** | **+10** |

- **Síntese do Juiz (C1):** O modelo não gerou nenhum comentário de code review para esta condição.
- **Síntese do Juiz (C2):** The reviewer accurately identified the defect, its interprocedural impact, provided a clear causal explanation, and offered a highly actionable and well-grounded fix.

## 5. Artefatos Completos Nesta Pasta

- Diff e Oráculo: [`diff.patch`](diff.patch) | [`oracle.json`](oracle.json)
- Análise Estática (CIA): [`changed-methods.json`](changed-methods.json) | [`impacted-methods.json`](impacted-methods.json) | [`impact-context.txt`](impact-context.txt)
- Prompts enviados ao revisor (`gpt-oss:120b`): [`prompt-c1.txt`](prompt-c1.txt) | [`prompt-c2.txt`](prompt-c2.txt)
- Revisões geradas: [`review-c1.json`](review-c1.json) | [`review-c2.json`](review-c2.json)
- Julgamento pointwise (`gemini-3.1-pro-preview`): [`judge-c1.json`](judge-c1.json) | [`judge-c2.json`](judge-c2.json) | [`evaluation.md`](evaluation.md)
