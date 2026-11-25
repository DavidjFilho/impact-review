# Estudo de Caso: `Gson-1` (Gson)

> **Estrato medium (8 → 10): C2 vincula a resolução de tipos genéricos aos chamadores impactados.**

## 1. Metadados e Oráculo (Defects4J)

- **Projeto / Bug:** `Gson` / `Gson-1`
- **Issue original:** https://github.com/google/gson/issues/40
- **Revisão `fixed` (`HEAD~1`):** `c6a4f55d1a9b191dbbd958c366091e567191ccab`
- **Commit `buggy` (`HEAD`):** `1e45d3a3ad6af873c211c840141829ca09a7fb84`
- **Mensagem do commit `fixed`:** `Fix for Issue #40.`
- **Estrato (`caller_density`):** `medium` (2 chamadores recuperados)
- **Tipo de patch:** `mixed` (`+1` / `-41` linhas em 1 arquivo(s))
- **Sintoma nos `trigger_tests`:** `contract_validation_exception` (1 teste(s))

## 2. Diff do Pull Request (`fixed -> buggy`)

```diff
diff --git a/gson/src/main/java/com/google/gson/TypeInfoFactory.java b/gson/src/main/java/com/google/gson/TypeInfoFactory.java
index 3085e8a..eaf3a10 100644
--- a/gson/src/main/java/com/google/gson/TypeInfoFactory.java
+++ b/gson/src/main/java/com/google/gson/TypeInfoFactory.java
@@ -90,16 +90,8 @@
         int indexOfActualTypeArgument = getIndex(classTypeVariables, fieldTypeVariable);
         Type[] actualTypeArguments = objParameterizedType.getActualTypeArguments();
         return actualTypeArguments[indexOfActualTypeArgument];
-      } else if (typeToEvaluate instanceof TypeVariable<?>) {
-        Type theSearchedType = null;
 
-        do {
-          theSearchedType = extractTypeForHierarchy(parentType, (TypeVariable<?>) typeToEvaluate);
-        } while ((theSearchedType != null) && (theSearchedType instanceof TypeVariable<?>));
 
-        if (theSearchedType != null) {
-          return theSearchedType;
-        }
       }
 
       throw new UnsupportedOperationException("Expecting parameterized type, got " + parentType
@@ -114,43 +106,11 @@
     }
   }
 
-  private static Type extractTypeForHierarchy(Type parentType, TypeVariable<?> typeToEvaluate) {
-    Class<?> rawParentType = null;
-    if (parentType instanceof Class<?>) {
-      rawParentType = (Class<?>) parentType;
-    } else if (parentType instanceof ParameterizedType) {
-      ParameterizedType parentTypeAsPT = (ParameterizedType) parentType;
-      rawParentType = (Class<?>) parentTypeAsPT.getRawType();
-    } else {
-      return null;
-    }
 
-    Type superClass = rawParentType.getGenericSuperclass();
-    if (superClass instanceof ParameterizedType
-        && ((ParameterizedType) superClass).getRawType() == typeToEvaluate.getGenericDeclaration()) {
       // Evaluate type on this type
-      TypeVariable<?>[] classTypeVariables =
-          ((Class<?>) ((ParameterizedType) superClass).getRawType()).getTypeParameters();
-      int indexOfActualTypeArgument = getIndex(classTypeVariables, typeToEvaluate);
 
-      Type[] actualTypeArguments = null;
-      if (parentType instanceof Class<?>) {
-        actualTypeArguments = ((ParameterizedType) superClass).getActualTypeArguments();
-      } else if (parentType instanceof ParameterizedType) {
-        actualTypeArguments = ((ParameterizedType) parentType).getActualTypeArguments();
-      } else {
-        return null;
-      }
 
-      return actualTypeArguments[indexOfActualTypeArgument];
-    }
 
-    Type searchedType = null;
-    if (superClass != null) {
-      searchedType = extractTypeForHierarchy(superClass, typeToEvaluate);
-    }
-    return searchedType;
-  }
 
   private static Type[] extractRealTypes(
       Type[] actualTypeArguments, Type parentType, Class<?> rawParentClass) {
```

## 3. Análise Estática (CIA — profundidade 1)

- **Método(s) modificado(s):**
  - `com.google.gson.TypeInfoFactory#getActualType(java.lang.reflect.Type,java.lang.reflect.Type,java.lang.Class)`
- **Chamadores recuperados (2, 100% `RESOLVED`):**
  - `com.google.gson.TypeInfoFactory#getTypeInfoForField(java.lang.reflect.Field,java.lang.reflect.Type)`
  - `com.google.gson.TypeInfoFactory#extractRealTypes(java.lang.reflect.Type[],java.lang.reflect.Type,java.lang.Class)`

## 4. Resultado C1 vs. C2 (Gemini 3.1 Pro — Pointwise)

| Dimensão | C1 (Diff-Only) | C2 (Diff + CIA) | Δ |
|---|---:|---:|---:|
| Detecção do Defeito | 2 / 2 | 2 / 2 | +0 |
| Consciência Interprocedural | 1 / 2 | 2 / 2 | +1 |
| Explicação Causal | 2 / 2 | 2 / 2 | +0 |
| Acionabilidade | 2 / 2 | 2 / 2 | +0 |
| Grounding / Não-Alucinação | 1 / 2 | 2 / 2 | +1 |
| **TOTAL** | **8 / 10** | **10 / 10** | **+2** |

- **Síntese do Juiz (C1):** The reviewer accurately detected the defect and provided a strong causal explanation and actionable suggestion. However, it lacked specific interprocedural impact details and included a minor hallucination regarding a related method name.
- **Síntese do Juiz (C2):** The reviewer accurately detected the defect, explained the causal mechanism, identified the interprocedural impact on specific callers, provided actionable advice to restore the contract, and remained perfectly grounded in the code.

## 5. Artefatos Completos Nesta Pasta

- Diff e Oráculo: [`diff.patch`](diff.patch) | [`oracle.json`](oracle.json)
- Análise Estática (CIA): [`changed-methods.json`](changed-methods.json) | [`impacted-methods.json`](impacted-methods.json) | [`impact-context.txt`](impact-context.txt)
- Prompts enviados ao revisor (`gpt-oss:120b`): [`prompt-c1.txt`](prompt-c1.txt) | [`prompt-c2.txt`](prompt-c2.txt)
- Revisões geradas: [`review-c1.json`](review-c1.json) | [`review-c2.json`](review-c2.json)
- Julgamento pointwise (`gemini-3.1-pro-preview`): [`judge-c1.json`](judge-c1.json) | [`judge-c2.json`](judge-c2.json) | [`evaluation.md`](evaluation.md)
