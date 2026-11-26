# ImpactReview — Exemplos Detalhados dos Casos do Experimento (12 Estudos de Caso)

Esta pasta reúne **12 casos característicos** do experimento da Fase 2 (`n = 50`, Defects4J) — **3 de cada um dos 4 projetos** (`Csv`, `Gson`, `JacksonCore` e `Time`) — selecionados para ilustrar:
- Ganhos reportados de C2 sobre C1 em diferentes estratos de densidade de chamadores (`low`, `medium`, `high`), como `Time-23` (`7 → 10`);
- Casos de remoção pura, estruturas históricas (`JodaTime/`) e bugs sutis sem efeito teto (`Time-10`);
- **Transparência científica e limites do juiz automatizado:** inclui 3 dos 4 casos em que C1 superou C2 (`Gson-4`, `JacksonCore-22`, `Time-5`) e um **caso emblemático de falha do LLM-as-a-Judge (`Csv-3`)**, em que C2 inverteu a semântica do diff e ainda recebeu `10/10`.

Cada subpasta contém o conjunto completo de artefatos inspecionáveis do caso: `CASE_STUDY.md` (guia de leitura), `diff.patch`, `changed-methods.json`, `impacted-methods.json`, `impact-context.txt`, `prompt-c1.txt`, `prompt-c2.txt`, `review-c1.json`, `review-c2.json`, `judge-c1.json`, `judge-c2.json`, `evaluation.md` e `oracle.json`.

| Projeto | Caso | Estrato | Chamadores | C1 | C2 | Δ | Por que este exemplo é característico |
|---|---|---|---:|---:|---:|---:|---|
| **Csv** | [`Csv-3`](Csv/Csv-3/CASE_STUDY.md) | `medium` | 2 | 0 | 10 | +10 | **Falha do juiz LLM (0 → 10):** C1 não emite alerta; C2 inverte a interpretação do diff (`END_OF_STREAM` foi removido, não retornado) e ainda assim recebe `10/10` do Gemini 3.1 Pro. |
| **Csv** | [`Csv-1`](Csv/Csv-1/CASE_STUDY.md) | `medium` | 5 | 8 | 10 | +2 | Miopia clássica do diff (8 → 10): C2 conecta ExtendedBufferedReader#read() ao impacto no CSVLexer. |
| **Csv** | [`Csv-6`](Csv/Csv-6/CASE_STUDY.md) | `low` | 1 | 8 | 10 | +2 | Estrato low + remoção pura (8 → 10): um único chamador já esclarece o contrato de CSVRecord#toMap(). |
| **Gson** | [`Gson-1`](Gson/Gson-1/CASE_STUDY.md) | `medium` | 2 | 8 | 10 | +2 | Estrato medium (8 → 10): C2 vincula a resolução de tipos genéricos aos chamadores impactados. |
| **Gson** | [`Gson-7`](Gson/Gson-7/CASE_STUDY.md) | `high` | 10 | 8 | 10 | +2 | Estrato high no teto de 10 chamadores (8 → 10): ganho sustentado mesmo sob alto fan-in. |
| **Gson** | [`Gson-4`](Gson/Gson-4/CASE_STUDY.md) | `high` | 10 | 10 | 9 | -1 | Vitória de C1 sob alto fan-in (10 → 9): exemplo transparente de leve dispersão em estrato high. |
| **JacksonCore** | [`JacksonCore-4`](JacksonCore/JacksonCore-4/CASE_STUDY.md) | `low` | 1 | 8 | 10 | +2 | Estrato low (8 → 10): 1 chamador direto expõe o impacto do redimensionamento de TextBuffer. |
| **JacksonCore** | [`JacksonCore-11`](JacksonCore/JacksonCore-11/CASE_STUDY.md) | `medium` | 4 | 8 | 10 | +2 | Estrato medium (8 → 10): 4 chamadores ilustram o impacto na realocação da tabela de símbolos. |
| **JacksonCore** | [`JacksonCore-22`](JacksonCore/JacksonCore-22/CASE_STUDY.md) | `medium` | 2 | 9 | 8 | -1 | Vitória de C1 em estrato medium (9 → 8): exemplo transparente de regressão leve em C2. |
| **Time** | [`Time-10`](Time/Time-10/CASE_STUDY.md) | `high` | 7 | 5 | 7 | +2 | Caso desafiador sem efeito teto (5 → 7, estrato high): bug sutil de ano bissexto (1972) em MonthDay. |
| **Time** | [`Time-23`](Time/Time-23/CASE_STUDY.md) | `low` | 1 | 7 | 10 | +3 | Maior ganho em Time (7 → 10, estrato low): estrutura histórica JodaTime/ + ganho em Grounding e Interprocedural. |
| **Time** | [`Time-5`](Time/Time-5/CASE_STUDY.md) | `low` | 1 | 9 | 8 | -1 | Vitória de C1 em estrato low (9 → 8): exemplo transparente de caso em que C1 superou C2. |
