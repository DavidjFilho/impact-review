# Lote 1: SCALE_MISMATCH (PR-01 a PR-04)

## Contexto da Categoria
- **Categoria:** `SCALE_MISMATCH`
- **Definição:** Inconsistência de escala e conversão de unidades temporais (ex.: milissegundos vs. segundos, minutos vs. horas, truncamento em divisões inteiras antes da agregação).
- **Mecanismo da Falha:** O método causador parece razoável em isolamento, mas altera a escala ou unidade assumida silenciosamente pelo método chamador externo, gerando respostas incorretas em tempo de execução sem erros de sintaxe ou exceções diretas no diff.

---

## Prompt de Execução para Agente / LLM

```text
Utilize as diretrizes em prompts/mutation_prompt.md e gere o Lote 1 completo (casos PR-01, PR-02, PR-03 e PR-04) na categoria SCALE_MISMATCH, inspecionando os métodos em data/joda-time conforme a especificação abaixo.
```

---

## Especificação Detalhada dos Casos

### Caso PR-01
- **Título:** standardPeriodIn passa a converter cada campo para a unidade-alvo antes de acumular
- **Arquivo Alvo:** `src/main/java/org/joda/time/base/BaseSingleFieldPeriod.java`
- **Método Alvo:** `standardPeriodIn(ReadablePeriod, long)`
- **Arquivo Impactado:** `src/main/java/org/joda/time/Hours.java`
- **Método Impactado:** `standardHoursIn(ReadablePeriod)`
- **Instrução de Mutação:** Em vez de somar milissegundos totais e dividir por `millisPerUnit` no final, calcule `unitsPerField = field.getUnitMillis() / millisPerUnit` por campo antes de somar. Isso trunca campos sub-unidade para zero.

### Caso PR-02
- **Título:** Duration.toStandardSeconds passa a calcular minutos em vez de segundos
- **Arquivo Alvo:** `src/main/java/org/joda/time/Duration.java`
- **Método Alvo:** `toStandardSeconds()`
- **Arquivo Impactado:** `src/main/java/org/joda/time/Seconds.java`
- **Método Impactado:** `standardSecondsIn(ReadableDuration)`
- **Instrução de Mutação:** Altere o método para dividir os milissegundos por 60000 (minutos) em vez de `DateTimeConstants.MILLIS_PER_SECOND` (1000), resultando em valor 60x menor.

### Caso PR-03
- **Título:** Days.toStandardHours assume jornada de 12 horas em vez de 24 horas
- **Arquivo Alvo:** `src/main/java/org/joda/time/Days.java`
- **Método Alvo:** `toStandardHours()`
- **Arquivo Impactado:** `src/main/java/org/joda/time/Hours.java`
- **Método Impactado:** `standardHoursIn(ReadablePeriod)`
- **Instrução de Mutação:** Multiplique `getValue()` por 12 em vez de `DateTimeConstants.HOURS_PER_DAY` (24). O chamador externo assume que 1 dia corresponde a 24 horas.

### Caso PR-04
- **Título:** DateTimeZone.forOffsetHours multiplica por 60 em vez de 3600000 ms
- **Arquivo Alvo:** `src/main/java/org/joda/time/DateTimeZone.java`
- **Método Alvo:** `forOffsetHours(int)`
- **Arquivo Impactado:** `src/main/java/org/joda/time/DateTimeZone.java`
- **Método Impactado:** `forOffsetHoursMinutes(int, int)`
- **Instrução de Mutação:** Ao delegar para `forOffsetMillis`, passe `(hoursOffset * 60)` ou confunda horas com minutos em vez de converter para milissegundos inteiros.

---

## Definição Estruturada dos Casos (JSON)

```json
[
  {
    "Id": "PR-01",
    "Lote": 1,
    "Category": "SCALE_MISMATCH",
    "Title": "standardPeriodIn passa a converter cada campo para a unidade-alvo antes de acumular",
    "TargetFile": "src/main/java/org/joda/time/base/BaseSingleFieldPeriod.java",
    "TargetMethod": "standardPeriodIn(ReadablePeriod, long)",
    "ImpactedFile": "src/main/java/org/joda/time/Hours.java",
    "ImpactedMethod": "standardHoursIn(ReadablePeriod)",
    "Instruction": "Em vez de somar milissegundos totais e dividir por millisPerUnit no final, calcule 'unitsPerField = field.getUnitMillis() / millisPerUnit' por campo antes de somar. Isso trunca campos sub-unidade para zero."
  },
  {
    "Id": "PR-02",
    "Lote": 1,
    "Category": "SCALE_MISMATCH",
    "Title": "Duration.toStandardSeconds passa a calcular minutos em vez de segundos",
    "TargetFile": "src/main/java/org/joda/time/Duration.java",
    "TargetMethod": "toStandardSeconds()",
    "ImpactedFile": "src/main/java/org/joda/time/Seconds.java",
    "ImpactedMethod": "standardSecondsIn(ReadableDuration)",
    "Instruction": "Altere o método para dividir os milissegundos por 60000 (minutos) em vez de DateTimeConstants.MILLIS_PER_SECOND (1000), resultando em valor 60x menor."
  },
  {
    "Id": "PR-03",
    "Lote": 1,
    "Category": "SCALE_MISMATCH",
    "Title": "Days.toStandardHours assume jornada de 12 horas em vez de 24 horas",
    "TargetFile": "src/main/java/org/joda/time/Days.java",
    "TargetMethod": "toStandardHours()",
    "ImpactedFile": "src/main/java/org/joda/time/Hours.java",
    "ImpactedMethod": "standardHoursIn(ReadablePeriod)",
    "Instruction": "Multiplique getValue() por 12 em vez de DateTimeConstants.HOURS_PER_DAY (24). O chamador externo assume que 1 dia corresponde a 24 horas."
  },
  {
    "Id": "PR-04",
    "Lote": 1,
    "Category": "SCALE_MISMATCH",
    "Title": "DateTimeZone.forOffsetHours multiplica por 60 em vez de 3600000 ms",
    "TargetFile": "src/main/java/org/joda/time/DateTimeZone.java",
    "TargetMethod": "forOffsetHours(int)",
    "ImpactedFile": "src/main/java/org/joda/time/DateTimeZone.java",
    "ImpactedMethod": "forOffsetHoursMinutes(int, int)",
    "Instruction": "Ao delegar para forOffsetMillis, passe (hoursOffset * 60) ou confunda horas com minutos em vez de converter para milissegundos inteiros."
  }
]
```
