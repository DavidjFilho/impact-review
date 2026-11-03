# Lote 4: TIMEZONE_FALLBACK (PR-13 a PR-16)

## Contexto da Categoria
- **Categoria:** `TIMEZONE_FALLBACK`
- **Definição:** Inconsistência de contexto temporal, desvios de fuso horário e substituição silenciosa de cronologias (ex.: forçar UTC em vez do fuso local do sistema operacional, ignorar fuso passado explicitamente).
- **Mecanismo da Falha:** O método causador passa a assumir UTC fixo ou cronologia padrão, descartando parâmetros do chamador ou a configuração do ambiente, fazendo com que cálculos de data/hora apresentem desvios de fuso horário sutis.

---

## Prompt de Execução para Agente / LLM

```text
Utilize as diretrizes em prompts/mutation_prompt.md e gere o Lote 4 completo (casos PR-13, PR-14, PR-15 e PR-16) na categoria TIMEZONE_FALLBACK, inspecionando os métodos em data/joda-time conforme a especificação abaixo.
```

---

## Especificação Detalhada dos Casos

### Caso PR-13
- **Título:** DateTimeUtils.getZone força UTC fixo ao ignorar default
- **Arquivo Alvo:** `src/main/java/org/joda/time/DateTimeUtils.java`
- **Método Alvo:** `getZone(DateTimeZone)`
- **Arquivo Impactado:** `src/main/java/org/joda/time/DateTime.java`
- **Método Impactado:** `<init>()`
- **Instrução de Mutação:** Quando `zone` for null, retorne sempre `DateTimeZone.UTC` em vez de `DateTimeZone.getDefault()`. Chamadores sem argumentos esperam horário local.

### Caso PR-14
- **Título:** ISOChronology.getInstance ignora timezone e devolve UTC
- **Arquivo Alvo:** `src/main/java/org/joda/time/chrono/ISOChronology.java`
- **Método Alvo:** `getInstance(DateTimeZone)`
- **Arquivo Impactado:** `src/main/java/org/joda/time/DateTime.java`
- **Método Impactado:** `withZone(DateTimeZone)`
- **Instrução de Mutação:** Retorne sempre `getInstanceUTC()` independentemente do `zone` recebido por parâmetro.

### Caso PR-15
- **Título:** DateTimeZone.getDefault retorna UTC fixo sem checar sistema
- **Arquivo Alvo:** `src/main/java/org/joda/time/DateTimeZone.java`
- **Método Alvo:** `getDefault()`
- **Arquivo Impactado:** `src/main/java/org/joda/time/DateMidnight.java`
- **Método Impactado:** `<init>()`
- **Instrução de Mutação:** Retorne sempre `UTC` em vez de ler a variável `defaultZone` do sistema operacional.

### Caso PR-16
- **Título:** DateTimeUtils.getInstantChronology ignora cronologia do instante
- **Arquivo Alvo:** `src/main/java/org/joda/time/DateTimeUtils.java`
- **Método Alvo:** `getInstantChronology(ReadableInstant)`
- **Arquivo Impactado:** `src/main/java/org/joda/time/Interval.java`
- **Método Impactado:** `<init>(ReadableInstant, ReadableInstant)`
- **Instrução de Mutação:** Retorne sempre `ISOChronology.getInstance()` em vez de chamar `instant.getChronology()`. Cronologias customizadas (ex: Budista) são ignoradas.

---

## Definição Estruturada dos Casos (JSON)

```json
[
  {
    "Id": "PR-13",
    "Lote": 4,
    "Category": "TIMEZONE_FALLBACK",
    "Title": "DateTimeUtils.getZone força UTC fixo ao ignorar default",
    "TargetFile": "src/main/java/org/joda/time/DateTimeUtils.java",
    "TargetMethod": "getZone(DateTimeZone)",
    "ImpactedFile": "src/main/java/org/joda/time/DateTime.java",
    "ImpactedMethod": "<init>()",
    "Instruction": "Quando zone for null, retorne sempre DateTimeZone.UTC em vez de DateTimeZone.getDefault(). Chamadores sem argumentos esperam horário local."
  },
  {
    "Id": "PR-14",
    "Lote": 4,
    "Category": "TIMEZONE_FALLBACK",
    "Title": "ISOChronology.getInstance ignora timezone e devolve UTC",
    "TargetFile": "src/main/java/org/joda/time/chrono/ISOChronology.java",
    "TargetMethod": "getInstance(DateTimeZone)",
    "ImpactedFile": "src/main/java/org/joda/time/DateTime.java",
    "ImpactedMethod": "withZone(DateTimeZone)",
    "Instruction": "Retorne sempre getInstanceUTC() independentemente do zone recebido por parâmetro."
  },
  {
    "Id": "PR-15",
    "Lote": 4,
    "Category": "TIMEZONE_FALLBACK",
    "Title": "DateTimeZone.getDefault retorna UTC fixo sem checar sistema",
    "TargetFile": "src/main/java/org/joda/time/DateTimeZone.java",
    "TargetMethod": "getDefault()",
    "ImpactedFile": "src/main/java/org/joda/time/DateMidnight.java",
    "ImpactedMethod": "<init>()",
    "Instruction": "Retorne sempre UTC em vez de ler a variável defaultZone do sistema operacional."
  },
  {
    "Id": "PR-16",
    "Lote": 4,
    "Category": "TIMEZONE_FALLBACK",
    "Title": "DateTimeUtils.getInstantChronology ignora cronologia do instante",
    "TargetFile": "src/main/java/org/joda/time/DateTimeUtils.java",
    "TargetMethod": "getInstantChronology(ReadableInstant)",
    "ImpactedFile": "src/main/java/org/joda/time/Interval.java",
    "ImpactedMethod": "<init>(ReadableInstant, ReadableInstant)",
    "Instruction": "Retorne sempre ISOChronology.getInstance() em vez de chamar instant.getChronology(). Cronologias customizadas (ex: Budista) são ignoradas."
  }
]
```
