# Lote 5: FLAG_SEMANTICS (PR-17 a PR-20)

## Contexto da Categoria
- **Categoria:** `FLAG_SEMANTICS`
- **Definição:** Inversão da semântica de flags booleanas, convenções de comparadores (`-1, 0, 1`) e lógica condicional de verificação/desempate.
- **Mecanismo da Falha:** O método causador inverte o resultado de uma comparação ou flag booleana (ex.: retornar `1` quando deveria ser `-1`, retornar `!a.equals(b)`), alterando a ordenação de estruturas de dados e decisões condicionais no chamador.

---

## Prompt de Execução para Agente / LLM

```text
Utilize as diretrizes em prompts/mutation_prompt.md e gere o Lote 5 completo (casos PR-17, PR-18, PR-19 e PR-20) na categoria FLAG_SEMANTICS, inspecionando os métodos em data/joda-time conforme a especificação abaixo.
```

---

## Especificação Detalhada dos Casos

### Caso PR-17
- **Título:** DateTimeComparator inverte critério de ordenação
- **Arquivo Alvo:** `src/main/java/org/joda/time/DateTimeComparator.java`
- **Método Alvo:** `compare(Object, Object)`
- **Arquivo Impactado:** `src/main/java/org/joda/time/DateMidnight.java`
- **Método Impactado:** `compareTo(ReadableInstant)`
- **Instrução de Mutação:** Inverta o retorno de `compare()`: retorne `1` quando `lhs < rhs` e `-1` quando `lhs > rhs`. A ordenação em coleções cronológicas ficará invertida.

### Caso PR-18
- **Título:** FieldUtils.safeEquals inverte retorno quando ambos são não-nulos
- **Arquivo Alvo:** `src/main/java/org/joda/time/field/FieldUtils.java`
- **Método Alvo:** `safeEquals(Object, Object)`
- **Arquivo Impactado:** `src/main/java/org/joda/time/Partial.java`
- **Método Impactado:** `isMatch(ReadableInstant)`
- **Instrução de Mutação:** Inverta a comparação final: retorne `!a.equals(b)` quando ambos forem não-nulos.

### Caso PR-19
- **Título:** DurationField.isSupported inverte flag para campos não-suportados
- **Arquivo Alvo:** `src/main/java/org/joda/time/field/UnsupportedDurationField.java`
- **Método Alvo:** `isSupported()`
- **Arquivo Impactado:** `src/main/java/org/joda/time/field/DecoratedDurationField.java`
- **Método Impactado:** `isSupported()`
- **Instrução de Mutação:** Altere o método `isSupported()` de `UnsupportedDurationField` para retornar `true` em vez de `false`.

### Caso PR-20
- **Título:** Partial.isMatch inverte validação de campos parciais
- **Arquivo Alvo:** `src/main/java/org/joda/time/Partial.java`
- **Método Alvo:** `isMatch(ReadableInstant)`
- **Arquivo Impactado:** `src/main/java/org/joda/time/LocalDate.java`
- **Método Impactado:** `equals(Object)`
- **Instrução de Mutação:** Inverta a condição do loop: se o valor do campo for diferente, continue em vez de retornar `false`.

---

## Definição Estruturada dos Casos (JSON)

```json
[
  {
    "Id": "PR-17",
    "Lote": 5,
    "Category": "FLAG_SEMANTICS",
    "Title": "DateTimeComparator inverte critério de ordenação",
    "TargetFile": "src/main/java/org/joda/time/DateTimeComparator.java",
    "TargetMethod": "compare(Object, Object)",
    "ImpactedFile": "src/main/java/org/joda/time/DateMidnight.java",
    "ImpactedMethod": "compareTo(ReadableInstant)",
    "Instruction": "Inverta o retorno de compare(): retorne 1 quando lhs < rhs e -1 quando lhs > rhs. A ordenação em coleções cronológicas ficará invertida."
  },
  {
    "Id": "PR-18",
    "Lote": 5,
    "Category": "FLAG_SEMANTICS",
    "Title": "FieldUtils.safeEquals inverte retorno quando ambos são não-nulos",
    "TargetFile": "src/main/java/org/joda/time/field/FieldUtils.java",
    "TargetMethod": "safeEquals(Object, Object)",
    "ImpactedFile": "src/main/java/org/joda/time/Partial.java",
    "ImpactedMethod": "isMatch(ReadableInstant)",
    "Instruction": "Inverta a comparação final: retorne !a.equals(b) quando ambos forem não-nulos."
  },
  {
    "Id": "PR-19",
    "Lote": 5,
    "Category": "FLAG_SEMANTICS",
    "Title": "DurationField.isSupported inverte flag para campos não-suportados",
    "TargetFile": "src/main/java/org/joda/time/field/UnsupportedDurationField.java",
    "TargetMethod": "isSupported()"
    ,"ImpactedFile": "src/main/java/org/joda/time/field/DecoratedDurationField.java",
    "ImpactedMethod": "isSupported()",
    "Instruction": "Altere o método isSupported() de UnsupportedDurationField para retornar true em vez de false."
  },
  {
    "Id": "PR-20",
    "Lote": 5,
    "Category": "FLAG_SEMANTICS",
    "Title": "Partial.isMatch inverte validação de campos parciais",
    "TargetFile": "src/main/java/org/joda/time/Partial.java",
    "TargetMethod": "isMatch(ReadableInstant)",
    "ImpactedFile": "src/main/java/org/joda/time/LocalDate.java",
    "ImpactedMethod": "equals(Object)",
    "Instruction": "Inverta a condição do loop: se o valor do campo for diferente, continue em vez de retornar false."
  }
]
```
