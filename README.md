# ImpactReview

Protótipo acadêmico de revisão de pull requests Java. Ele compara duas condições que usam o mesmo modelo, o mesmo system prompt e os mesmos parâmetros. A única diferença é o contexto estrutural.

O acompanhamento da implementação está em [IMPLEMENTATION_CHECKLIST.md](IMPLEMENTATION_CHECKLIST.md).

## 1. Problema

O diff de um pull request mostra o que mudou, mas esconde quem depende do código alterado. Um revisor, humano ou modelo, pode deixar passar uma quebra de contrato quando o chamador não aparece no diff.

## 2. Hipótese

O fornecimento de contexto estrutural obtido por análise estática melhora a capacidade de um LLM de identificar regressões, efeitos colaterais e quebras de contrato que não estão visíveis apenas no diff de um pull request.

Este protótipo não responde à hipótese. Ele produz as duas revisões para um estudo posterior.

## 3. C1 - Diff-only

```text
Pull Request -> diff -> LLM -> comentários de code review
```

O modelo recebe somente o diff unificado dos arquivos Java.

## 4. C2 - Diff + CIA

```text
Pull Request -> diff -> métodos alterados -> call graph
-> chamadores fora do diff -> diff + contexto estrutural
-> o mesmo LLM -> comentários de code review
```

Change Impact Analysis (CIA), neste protótipo, significa localizar os métodos que chamam os métodos alterados, até a profundidade pedida.

## 5. Arquitetura

```mermaid
flowchart TD
    A["Java Git Repository"] --> B["Git Diff"]
    A --> C["JavaParser"]

    B --> D["Changed Methods"]
    C --> E["Call Graph"]

    D --> F["Impact Analysis"]
    E --> F

    F --> G["Callers Outside Diff"]

    B --> H1["C1: Diff Only"]
    B --> H2["C2: Diff + CIA"]
    G --> H2

    H1 --> I1["LLM Review"]
    H2 --> I2["Same LLM Review"]

    I1 --> J1["review-c1.json"]
    I2 --> J2["review-c2.json"]

    J1 --> K["report.md"]
    J2 --> K
```

A aplicação é uma CLI Java 17. Não há Spring Boot, banco, frontend nem integração com GitHub.

## 6. Instalação

Requisitos:

- JDK 17 ou superior (o build emite bytecode 17);
- Maven 3.9 ou superior;
- Git, apenas para criar o repositório de demonstração.

```bash
mvn clean package
```

O executável fica em `target/impact-review.jar`.

## 7. Testes

```bash
mvn clean test
```

A suíte cobre o parser de diff, a detecção de métodos, o call graph, o analisador de impacto, o contexto estrutural, o isolamento dos prompts C1/C2 e o cliente HTTP com um servidor local.

## 8. Empacotamento

```bash
mvn clean package
```

## 9. Configuração do LLM

O cliente fala o protocolo de chat completions compatível com OpenAI, usando `java.net.http.HttpClient`. Não há SDK proprietário.

Copie `.env.example` e exporte as variáveis no terminal. O programa lê o ambiente; ele não carrega o arquivo `.env` sozinho.

```text
LLM_BASE_URL=http://localhost:11434/v1
LLM_API_KEY=
LLM_MODEL=qwen2.5-coder:7b
LLM_TEMPERATURE=0.1
```

Se `LLM_API_KEY` estiver vazia, o header `Authorization` não é enviado. Isso permite um servidor local como o Ollama.

As duas condições usam o mesmo modelo, a mesma temperatura, o mesmo system prompt e chamadas HTTP independentes. C1 não entra na conversa de C2.

## 10. Criação do demo

O template em `samples/ecommerce-template` está na versão BASE: `ShippingService.calculateFee` devolve o frete em reais e `CheckoutService.calculateOrderTotal` soma esse valor ao preço dos itens.

PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/create-demo-repo.ps1
```

Bash:

```bash
bash scripts/create-demo-repo.sh
```

O script cria `demo-repo/`, faz o commit BASE, troca o retorno de `calculateFee` para centavos inteiros e faz o commit HEAD. O diff contém só `ShippingService`. O script imprime os hashes e o comando pronto.

## 11. Dry-run

O dry-run não chama o LLM e não precisa de chave.

```bash
java -jar target/impact-review.jar review \
  --repo demo-repo \
  --base HEAD~1 \
  --head HEAD \
  --mode both \
  --depth 1 \
  --dry-run
```

Padrões: `--mode both` e `--depth 1`. `--output` aponta para `output` quando omitido.

## 12. Execução real

Com o servidor de modelo no ar:

```bash
java -jar target/impact-review.jar review \
  --repo demo-repo \
  --base HEAD~1 \
  --head HEAD \
  --mode both \
  --depth 1
```

`--mode diff` executa só C1. `--mode cia` executa só C2. `--mode both` executa as duas, em chamadas separadas.

## 13. Saídas

O diretório `output/` recebe:

```text
diff.patch
changed-methods.json
call-graph.json
impacted-methods.json
impact-context.txt
prompt-c1.txt
prompt-c2.txt
raw-c1.txt
raw-c2.txt
review-c1.json
review-c2.json
report.md
```

Arquivos de uma condição que não rodou podem ficar ausentes. No dry-run não há `raw-*.txt` nem `review-*.json`.

`prompt-c1.txt` contém o diff e não contém `CheckoutService`. `prompt-c2.txt` contém o diff e o método chamador. `report.md` lista métodos alterados, impacto e metadados. Ele não declara qual condição é melhor.

Se o modelo devolver cercas Markdown, elas são removidas antes do parse. Se o JSON continuar inválido, a resposta bruta é salva e o erro fica visível em `review-*.json` e no relatório.

## 14. Call graph

Para cada método e construtor explícito, o analisador percorre `MethodCallExpr` e tenta resolver a chamada com o Symbol Solver. A aresta guarda a direção chamador para chamado:

```text
CheckoutService.calculateOrderTotal()
        |
        | CALLS
        v
ShippingService.calculateFee()
```

O grafo fica em memória, num mapa. Chamadas resolvidas para a biblioteca padrão não entram no grafo. O impacto que interessa é entre métodos do projeto.

## 15. Fallback heurístico

Se o Symbol Solver falhar, a chamada é procurada pelo nome do método e pela quantidade de argumentos.

- Um único método do projeto combina: a aresta entra como `HEURISTIC`.
- Vários métodos combinam: a aresta é omitida e um warning é registrado.
- Nenhum método combina: a chamada fica sem aresta e um warning é registrado.

Uma resolução cujo tipo não coincide com o índice, mas cujo nome e aridade são únicos no projeto, também vira `HEURISTIC`.

## 16. Limitações

- Arquivos que não são Java ficam de fora do patch.
- Métodos apagados por completo não são mapeados na versão HEAD.
- O identificador é `pacote.Classe#metodo(quantidadeDeParametros)`. Duas sobrecargas com a mesma aridade colidem.
- Não há análise de `new`, de fluxo de dados nem de chamadas feitas só por reflexão.
- O grafo é montado com os fontes em disco. A árvore de trabalho precisa corresponder ao HEAD.
- `--depth 1` traz só chamadores diretos. `--depth 2` sobe mais um nível. Ciclos são cortados por um conjunto de visitados.
- No máximo 10 métodos impactados entram no contexto.
- O contexto envia o código do método impactado, não o arquivo inteiro.

Símbolo não resolvido, método sem range, arquivo Java inválido e chamada ambígua geram warning e a análise continua. O processo para só quando o repositório não existe, a ref Git é inválida, o diff não pode ser gerado ou a configuração essencial está ausente.

## 17. Relação com Change Impact Analysis

A CIA clássica estima o conjunto de entidades afetadas por uma mudança. Aqui o conjunto é obtido pelo call graph inverso: quem chama o método alterado, até a profundidade configurada. Métodos que já estão inteiros no diff não são repetidos no contexto enviado ao modelo.

## 18. Diferença entre C1 e C2

C1 e C2 compartilham modelo, temperatura, system prompt, formato JSON e parâmetros da requisição. A única diferença experimental é o bloco `STRUCTURAL IMPACT CONTEXT` no prompt de C2. C1 nunca recebe esse bloco nem o resultado de C2.

O system prompt pede JSON neste formato:

```json
{
  "comments": [
    {
      "severity": "LOW|MEDIUM|HIGH|CRITICAL",
      "category": "BUG|REGRESSION|CONTRACT|SIDE_EFFECT|NULLABILITY|TEST|OTHER",
      "file": "string|null",
      "line": 0,
      "message": "string",
      "reasoning": "string",
      "suggestion": "string",
      "related_method": "string|null"
    }
  ]
}
```

Sem problema concreto, a resposta esperada é `{ "comments": [] }`.

## 19. Trabalho futuro: LLM-as-a-Judge

Fora deste MVP. A avaliação futura deve ser pointwise: cada revisão é julgada sozinha. O juiz não deve escolher diretamente entre C1 e C2.

```text
review-c1.json -> Pointwise Judge -> metrics-c1.json
review-c2.json -> Pointwise Judge -> metrics-c2.json
```

A estrutura reservada, ainda sem uso, está em `Oracle`:

```java
public class Oracle {
    String bugDescription;
    String changedMethod;
    String impactedMethod;
    String expectedBehavior;
}
```

Não há chamada ao juiz nesta versão.

## 20. Checklist

O estado verificável da implementação está em [IMPLEMENTATION_CHECKLIST.md](IMPLEMENTATION_CHECKLIST.md).
