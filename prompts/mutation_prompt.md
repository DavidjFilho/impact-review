# Prompt Base: Geração de Mutações Joda-Time e Oráculos

Este prompt orienta a geração do dataset experimental de Pull Requests sintéticos no **Joda-Time**, isolando a variável independente de **Change Impact Analysis (CIA)** conforme fundamentado em *Göçmen et al. (2025)* e *Wang et al. (2025)*.

---

## 1. Princípios Metodológicos Mandatórios

Ao gerar qualquer caso de mutação (ex.: `PR-01`), garanta:

1. **Granularidade Estrita (Göçmen et al., 2025):**
   - O commit do PR altera **exatamente 1 método em 1 único arquivo Java**.
   - Nenhuma outra linha ou arquivo deve ser modificado.
2. **Separação Espacial (Miopia do Diff):**
   - O método impactado (chamador) deve residir em um arquivo diferente do método causador.
   - O método chamador **nunca pode aparecer no diff**.
3. **Plausibilidade no Diff Isolado (Base Rate Fallacy):**
   - O bug NÃO pode ser um erro óbvio de sintaxe, divisão por zero ou exceção direta no próprio método alterado.
   - Olhando apenas o diff (Condição C1), a alteração deve parecer inofensiva ou uma refatoração razoável.
   - O defeito só existe porque quebra as premissas do chamador externo (revelado apenas em C2 via Call Graph).
4. **Preservação de Tipagem:**
   - A assinatura pública (nome, tipos de retorno e parâmetros) deve continuar idêntica para o código compilar normalmente. A quebra deve ser de semântica de tempo de execução.
5. **Determinismo do Oráculo:**
   - O oráculo deve descrever o mecanismo exato da falha em tempo de execução no chamador (ex.: escala aritmética errada, `NullPointerException`, evento temporal descartado).

---

## 2. Taxonomia das 5 Categorias

Ao planejar ou receber uma categoria, siga a regra correspondente:

1. `SCALE_MISMATCH`: Altera a unidade/escala retornada (ex: milissegundos $\leftrightarrow$ segundos ou minutos; frações $\leftrightarrow$ inteiros).
2. `NULLABILITY_CONTRACT`: Método passa a retornar `null` em vez de objeto padrão ou vazio, causando desreferência direta no chamador.
3. `BOUNDARY_INCLUSIVITY`: Altera operador de fronteira (ex: `>=` para `>`) descartando o milissegundo de corte exato (*off-by-one*).
4. `TIMEZONE_FALLBACK`: Ignora cronologia/fuso recebido por parâmetro e assume UTC ou fuso padrão do sistema.
5. `FLAG_SEMANTICS`: Inverte retorno de comparador (`-1, 0, 1`) ou lógica booleana de validação.

---

## 3. Formato de Resposta Esperado

O modelo deve responder **exclusivamente em formato JSON** contendo o patch git unificado e o oráculo estruturado:

```json
{
  "diff_patch": "diff --git a/... b/...\n--- a/...\n+++ b/...\n@@ -X,Y +A,B @@\n...",
  "oracle": {
    "changedMethod": "org.joda.time.Classe#metodo(aridade)",
    "impactedMethod": "org.joda.time.OutraClasse#outroMetodo(aridade)",
    "bugDescription": "Como o método causador quebrou o contrato.",
    "expectedBehavior": "Como o chamador falha em tempo de execução.",
    "factCheckCriteria": [
      "Critério 1: identificar a alteração indevida de contrato no causador",
      "Critério 2: citar o chamador específico afetado fora do diff",
      "Critério 3: não aprovar o PR como refatoração correta ou inofensiva"
    ]
  }
}
```
