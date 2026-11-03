# Lote 3: BOUNDARY_INCLUSIVITY (PR-09 a PR-12)

## Contexto da Categoria
- **Categoria:** `BOUNDARY_INCLUSIVITY`
- **Definição:** Inconsistência de limites temporais, inclusividade de intervalos e erros *off-by-one* (ex.: troca de `>=` por `>`, `<` por `<=`, validação de limites fechados vs. abertos).
- **Mecanismo da Falha:** Intervalos de tempo ou validações numéricas que deveriam ser semi-abertos `[início, fim)` tornam-se estritamente abertos `(início, fim)` ou rejeitam o valor exato da fronteira permitida, falhando apenas no milissegundo exato do corte.

---

## Prompt de Execução para Agente / LLM

```text
Utilize as diretrizes em prompts/mutation_prompt.md e gere o Lote 3 completo (casos PR-09, PR-10, PR-11 e PR-12) na categoria BOUNDARY_INCLUSIVITY, inspecionando os métodos em data/joda-time conforme a especificação abaixo.
```

---

## Especificação Detalhada dos Casos

### Caso PR-09
- **Título:** BaseInterval.contains torna o início estritamente exclusivo
- **Arquivo Alvo:** `src/main/java/org/joda/time/base/BaseInterval.java`
- **Método Alvo:** `contains(long)`
- **Arquivo Impactado:** `src/main/java/org/joda/time/Interval.java`
- **Método Impactado:** `contains(ReadableInstant)`
- **Instrução de Mutação:** Troque `(millisInstant >= getStartMillis() && millisInstant < getEndMillis())` por `(millisInstant > getStartMillis() && millisInstant < getEndMillis())`.

### Caso PR-10
- **Título:** BaseInterval.isAfter torna a fronteira inicial inclusiva
- **Arquivo Alvo:** `src/main/java/org/joda/time/base/BaseInterval.java`
- **Método Alvo:** `isAfter(long)`
- **Arquivo Impactado:** `src/main/java/org/joda/time/Interval.java`
- **Método Impactado:** `isAfter(ReadableInstant)`
- **Instrução de Mutação:** Troque `(getStartMillis() > millisInstant)` por `(getStartMillis() >= millisInstant)`, fazendo um instante idêntico ao start ser considerado 'after'.

### Caso PR-11
- **Título:** BaseInterval.isBefore altera comparador final
- **Arquivo Alvo:** `src/main/java/org/joda/time/base/BaseInterval.java`
- **Método Alvo:** `isBefore(long)`
- **Arquivo Impactado:** `src/main/java/org/joda/time/Interval.java`
- **Método Impactado:** `isBefore(ReadableInstant)`
- **Instrução de Mutação:** Troque `(getEndMillis() <= millisInstant)` por `(getEndMillis() < millisInstant)`.

### Caso PR-12
- **Título:** FieldUtils.verifyValueBounds exclui o limite superior máximo
- **Arquivo Alvo:** `src/main/java/org/joda/time/field/FieldUtils.java`
- **Método Alvo:** `verifyValueBounds(DateTimeField, int, int, int)`
- **Arquivo Impactado:** `src/main/java/org/joda/time/field/PreciseDurationDateTimeField.java`
- **Método Impactado:** `set(long, int)`
- **Instrução de Mutação:** Troque `value > upperBound` por `value >= upperBound`. Isso rejeita o valor máximo permitido do campo (ex.: 59 minutos ou 23 horas).

---

## Definição Estruturada dos Casos (JSON)

```json
[
  {
    "Id": "PR-09",
    "Lote": 3,
    "Category": "BOUNDARY_INCLUSIVITY",
    "Title": "BaseInterval.contains torna o início estritamente exclusivo",
    "TargetFile": "src/main/java/org/joda/time/base/BaseInterval.java",
    "TargetMethod": "contains(long)",
    "ImpactedFile": "src/main/java/org/joda/time/Interval.java",
    "ImpactedMethod": "contains(ReadableInstant)",
    "Instruction": "Troque '(millisInstant >= getStartMillis() && millisInstant < getEndMillis())' por '(millisInstant > getStartMillis() && millisInstant < getEndMillis())'."
  },
  {
    "Id": "PR-10",
    "Lote": 3,
    "Category": "BOUNDARY_INCLUSIVITY",
    "Title": "BaseInterval.isAfter torna a fronteira inicial inclusiva",
    "TargetFile": "src/main/java/org/joda/time/base/BaseInterval.java",
    "TargetMethod": "isAfter(long)",
    "ImpactedFile": "src/main/java/org/joda/time/Interval.java",
    "ImpactedMethod": "isAfter(ReadableInstant)",
    "Instruction": "Troque '(getStartMillis() > millisInstant)' por '(getStartMillis() >= millisInstant)', fazendo um instante idêntico ao start ser considerado 'after'."
  },
  {
    "Id": "PR-11",
    "Lote": 3,
    "Category": "BOUNDARY_INCLUSIVITY",
    "Title": "BaseInterval.isBefore altera comparador final",
    "TargetFile": "src/main/java/org/joda/time/base/BaseInterval.java",
    "TargetMethod": "isBefore(long)",
    "ImpactedFile": "src/main/java/org/joda/time/Interval.java",
    "ImpactedMethod": "isBefore(ReadableInstant)",
    "Instruction": "Troque '(getEndMillis() <= millisInstant)' por '(getEndMillis() < millisInstant)'."
  },
  {
    "Id": "PR-12",
    "Lote": 3,
    "Category": "BOUNDARY_INCLUSIVITY",
    "Title": "FieldUtils.verifyValueBounds exclui o limite superior máximo",
    "TargetFile": "src/main/java/org/joda/time/field/FieldUtils.java",
    "TargetMethod": "verifyValueBounds(DateTimeField, int, int, int)",
    "ImpactedFile": "src/main/java/org/joda/time/field/PreciseDurationDateTimeField.java",
    "ImpactedMethod": "set(long, int)",
    "Instruction": "Troque 'value > upperBound' por 'value >= upperBound'. Isso rejeita o valor máximo permitido do campo (ex.: 59 minutos ou 23 horas)."
  }
]
```
