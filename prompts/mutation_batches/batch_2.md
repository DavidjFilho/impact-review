# Lote 2: NULLABILITY_CONTRACT (PR-05 a PR-08)

## Contexto da Categoria
- **Categoria:** `NULLABILITY_CONTRACT`
- **Definição:** Violação de contratos de nulidade e remoção indevida de fallbacks defensivos (ex.: retornar `null` em vez de objeto padrão singleton ou vazio).
- **Mecanismo da Falha:** Métodos utilitários ou de fábrica que tradicionalmente garantiam não-nulidade passam a retornar `null` quando recebem parâmetros nulos ou sob condições limítrofes, provocando `NullPointerException` imediato no chamador externo que confiava no fallback.

---

## Prompt de Execução para Agente / LLM

```text
Utilize as diretrizes em prompts/mutation_prompt.md e gere o Lote 2 completo (casos PR-05, PR-06, PR-07 e PR-08) na categoria NULLABILITY_CONTRACT, inspecionando os métodos em data/joda-time conforme a especificação abaixo.
```

---

## Especificação Detalhada dos Casos

### Caso PR-05
- **Título:** DateTimeUtils.getChronology retorna null quando o parâmetro for nulo
- **Arquivo Alvo:** `src/main/java/org/joda/time/DateTimeUtils.java`
- **Método Alvo:** `getChronology(Chronology)`
- **Arquivo Impactado:** `src/main/java/org/joda/time/base/BaseDateTime.java`
- **Método Impactado:** `checkChronology(Chronology)`
- **Instrução de Mutação:** Remova o fallback `if (chrono == null) return ISOChronology.getInstance();` e retorne `null` diretamente. Construtores de `DateTime` e `BaseDateTime` que passam `null` irão falhar.

### Caso PR-06
- **Título:** DateTimeUtils.getZone retorna null quando o fuso for nulo
- **Arquivo Alvo:** `src/main/java/org/joda/time/DateTimeUtils.java`
- **Método Alvo:** `getZone(DateTimeZone)`
- **Arquivo Impactado:** `src/main/java/org/joda/time/chrono/ISOChronology.java`
- **Método Impactado:** `getInstance(DateTimeZone)`
- **Instrução de Mutação:** Remova o fallback para `DateTimeZone.getDefault()` quando `zone == null` e retorne `null`. Chamadores como `ISOChronology.getInstance` desreferenciam o fuso retornado.

### Caso PR-07
- **Título:** DateTimeUtils.getDurationMillis remove null-check de duration
- **Arquivo Alvo:** `src/main/java/org/joda/time/DateTimeUtils.java`
- **Método Alvo:** `getDurationMillis(ReadableDuration)`
- **Arquivo Impactado:** `src/main/java/org/joda/time/base/BaseInterval.java`
- **Método Impactado:** `<init>(ReadableInstant, ReadableDuration)`
- **Instrução de Mutação:** Remova `if (duration == null) return 0L;` e chame `duration.getMillis()` diretamente. O chamador `BaseInterval` confiava no fallback para `0L`.

### Caso PR-08
- **Título:** PeriodType.standard retorna null se o cache estiver vazio
- **Arquivo Alvo:** `src/main/java/org/joda/time/PeriodType.java`
- **Método Alvo:** `standard()`
- **Arquivo Impactado:** `src/main/java/org/joda/time/base/BasePeriod.java`
- **Método Impactado:** `checkPeriodType(PeriodType)`
- **Instrução de Mutação:** Se a variável estática `cStandard` for nula, retorne `null` em vez de instanciá-la defensivamente.

---

## Definição Estruturada dos Casos (JSON)

```json
[
  {
    "Id": "PR-05",
    "Lote": 2,
    "Category": "NULLABILITY_CONTRACT",
    "Title": "DateTimeUtils.getChronology retorna null quando o parâmetro for nulo",
    "TargetFile": "src/main/java/org/joda/time/DateTimeUtils.java",
    "TargetMethod": "getChronology(Chronology)",
    "ImpactedFile": "src/main/java/org/joda/time/base/BaseDateTime.java",
    "ImpactedMethod": "checkChronology(Chronology)",
    "Instruction": "Remova o fallback 'if (chrono == null) return ISOChronology.getInstance();' e retorne null diretamente. Construtores de DateTime que passam null irão falhar."
  },
  {
    "Id": "PR-06",
    "Lote": 2,
    "Category": "NULLABILITY_CONTRACT",
    "Title": "DateTimeUtils.getZone retorna null quando o fuso for nulo",
    "TargetFile": "src/main/java/org/joda/time/DateTimeUtils.java",
    "TargetMethod": "getZone(DateTimeZone)",
    "ImpactedFile": "src/main/java/org/joda/time/chrono/ISOChronology.java",
    "ImpactedMethod": "getInstance(DateTimeZone)",
    "Instruction": "Remova o fallback para DateTimeZone.getDefault() quando zone == null e retorne null. Chamadores como ISOChronology.getInstance desreferenciam o fuso."
  },
  {
    "Id": "PR-07",
    "Lote": 2,
    "Category": "NULLABILITY_CONTRACT",
    "Title": "DateTimeUtils.getDurationMillis remove null-check de duration",
    "TargetFile": "src/main/java/org/joda/time/DateTimeUtils.java",
    "TargetMethod": "getDurationMillis(ReadableDuration)",
    "ImpactedFile": "src/main/java/org/joda/time/base/BaseInterval.java",
    "ImpactedMethod": "<init>(ReadableInstant, ReadableDuration)",
    "Instruction": "Remova 'if (duration == null) return 0L;' e chame duration.getMillis() diretamente. O chamador BaseInterval confiava no fallback para 0L."
  },
  {
    "Id": "PR-08",
    "Lote": 2,
    "Category": "NULLABILITY_CONTRACT",
    "Title": "PeriodType.standard retorna null se o cache estiver vazio",
    "TargetFile": "src/main/java/org/joda/time/PeriodType.java",
    "TargetMethod": "standard()",
    "ImpactedFile": "src/main/java/org/joda/time/base/BasePeriod.java",
    "ImpactedMethod": "checkPeriodType(PeriodType)",
    "Instruction": "Se a variável estática cStandard for nula, retorne null em vez de instanciá-la defensivamente."
  }
]
```
