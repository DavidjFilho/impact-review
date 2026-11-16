#!/usr/bin/env bash
# ==============================================================================
# ImpactReview: Executor de Revisão de Código (C1 vs C2)
#
# Provedor padrão: Ollama Cloud (via https://ollama.com/v1) ou Google Gemini 3.1 Pro
#
# Uso:
#   ./scripts/run-review.sh -i PR-01              # Executa apenas o caso PR-01 com o Gemini
#   ./scripts/run-review.sh -i PR-01 --dry-run    # Simula análise estática localmente
#   ./scripts/run-review.sh                       # Executa todos os casos do benchmark
#   ./scripts/run-review.sh -m diff               # Executa apenas a condição C1 (diff-only)
#   ./scripts/run-review.sh -m cia                # Executa apenas a condição C2 (diff + cia)
#   ./scripts/run-review.sh -d 2                  # Profundidade 2 no Call Graph
#   ./scripts/run-review.sh -o output/runs/run-2  # Grava em outro diretório (repetições)
# ==============================================================================
set -eo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="$ROOT/.env"
JODA_DIR="$ROOT/data/joda-time"
PATCHES_DIR="$ROOT/data/patches"
ORACLES_DIR="$ROOT/data/oracles"
JAR_PATH="$ROOT/target/impact-review.jar"

# Parâmetros padrão
ID=""
MODE="both"
DEPTH=1
MODEL=""
PROVIDER="${REVIEWER_PROVIDER:-ollama}"
DRY_RUN=false
OUTPUT_ROOT="output/benchmark"

while [[ $# -gt 0 ]]; do
    case "$1" in
        -i|--id|-Id)
            ID="$2"
            shift 2
            ;;
        -m|--mode|-Mode)
            MODE="$2"
            shift 2
            ;;
        -d|--depth|-Depth)
            DEPTH="$2"
            shift 2
            ;;
        --model|-Model)
            MODEL="$2"
            shift 2
            ;;
        -p|--provider|-Provider)
            PROVIDER="$2"
            shift 2
            ;;
        -o|--output-dir|-OutputDir)
            OUTPUT_ROOT="$2"
            shift 2
            ;;
        --dry-run|--dryrun|-DryRun|--simular|-Simular)
            DRY_RUN=true
            shift
            ;;
        -h|--help)
            echo "Uso: $0 [-i PR-XX] [-m both|diff|cia] [-d profundidade] [--model modelo] [-p gemini|ollama] [-o dir_saida] [--dry-run]"
            exit 0
            ;;
        *)
            echo "Opção desconhecida: $1"
            exit 1
            ;;
    esac
done

# 1. Carrega variáveis do arquivo .env automaticamente
if [ -f "$ENV_FILE" ]; then
    while IFS= read -r line || [ -n "$line" ]; do
        line=$(echo "$line" | tr -d '\r')
        case "$line" in
            \#*|"") continue ;;
            *=*)
                key="${line%%=*}"
                val="${line#*=}"
                key=$(echo "$key" | xargs)
                val=$(echo "$val" | xargs)
                export "$key"="$val"
                ;;
        esac
    done < "$ENV_FILE"
fi

# 2. Validações preliminares do ambiente
if [ ! -f "$JAR_PATH" ]; then
    echo -e "\033[31m[ERRO] target/impact-review.jar não encontrado. Execute 'mvn clean package' primeiro.\033[0m"
    exit 1
fi

if [ ! -d "$JODA_DIR" ]; then
    echo -e "\033[31m[ERRO] Repositório 'data/joda-time' não encontrado.\033[0m"
    exit 1
fi

if [ ! -d "$ORACLES_DIR" ]; then
    echo -e "\033[31m[ERRO] Diretório 'data/oracles' não encontrado.\033[0m"
    exit 1
fi

# 3. Configura credenciais e modelo se NÃO for DryRun
if [ "$DRY_RUN" = false ]; then
    if [ "$PROVIDER" = "gemini" ]; then
        api_key="${GEMINI_API_KEY:-${GOOGLE_API_KEY:-}}"
        if [ -z "$api_key" ] && [[ "${LLM_API_KEY:-}" =~ ^AIzaSy ]]; then
            api_key="$LLM_API_KEY"
        fi

        if [ -z "$api_key" ] || [[ "$api_key" =~ ^AIzaSy_SEU_TOKEN|^seu_token ]]; then
            echo ""
            echo -e "\033[31mERRO: GEMINI_API_KEY não encontrada no arquivo .env!\033[0m"
            echo -e "\033[33mAdicione sua chave do Google AI Studio no arquivo .env:\033[0m"
            echo "GEMINI_API_KEY=AIzaSy..."
            echo -e "\033[36mObtenha uma chave gratuita em: https://aistudio.google.com/apikey\033[0m"
            echo ""
            exit 1
        fi

        export LLM_BASE_URL="https://generativelanguage.googleapis.com/v1beta/openai"
        export LLM_API_KEY="$api_key"
        export OLLAMA_API_KEY="$api_key"

        if [ -z "$MODEL" ]; then
            MODEL="${GEMINI_MODEL:-gemini-3.1-pro-preview}"
        fi
        export LLM_TEMPERATURE="0.1"
    else
        # Provedor Revisor: Ollama Cloud (https://ollama.com/v1)
        base_url="${REVIEWER_BASE_URL:-${LLM_BASE_URL:-https://ollama.com/v1}}"
        api_key="${REVIEWER_API_KEY:-${LLM_API_KEY:-${OLLAMA_API_KEY:-}}}"

        if [ -z "$api_key" ] || [[ "$api_key" =~ ^seu_token|^gsk_ ]]; then
            echo ""
            echo -e "\033[31mERRO: Token do Ollama Cloud não encontrado no arquivo .env!\033[0m"
            echo -e "\033[33mDefina LLM_API_KEY ou REVIEWER_API_KEY no arquivo .env.\033[0m"
            echo ""
            exit 1
        fi

        export LLM_BASE_URL="$base_url"
        export LLM_API_KEY="$api_key"
        export OLLAMA_API_KEY="$api_key"
        export REVIEWER_BASE_URL="$base_url"
        export REVIEWER_API_KEY="$api_key"

        if [ -z "$MODEL" ]; then
            MODEL="${REVIEWER_MODEL:-${LLM_MODEL:-gpt-oss:120b}}"
        fi
        export LLM_TEMPERATURE="${REVIEWER_TEMPERATURE:-${LLM_TEMPERATURE:-0.1}}"
        export REVIEWER_TEMPERATURE="$LLM_TEMPERATURE"
    fi

    export LLM_MODEL="$MODEL"
    export REVIEWER_MODEL="$MODEL"
fi

# 4. Seleciona os casos a processar
oracle_files=()
if [ -n "$ID" ]; then
    if [ -f "$ORACLES_DIR/$ID.json" ]; then
        oracle_files+=("$ORACLES_DIR/$ID.json")
    else
        echo -e "\033[33m[AVISO] Oráculo '$ORACLES_DIR/$ID.json' não encontrado.\033[0m"
        exit 0
    fi
else
    while IFS= read -r f; do
        oracle_files+=("$f")
    done < <(find "$ORACLES_DIR" -maxdepth 1 -name "*.json" | sort)
fi

if [ ${#oracle_files[@]} -eq 0 ]; then
    echo -e "\033[33m[AVISO] Nenhum oráculo encontrado em $ORACLES_DIR.\033[0m"
    exit 0
fi

echo -e "\033[36m==========================================================\033[0m"
echo -e "\033[36m ImpactReview: Revisão de Código\033[0m"
echo -e "\033[32m Total de casos: ${#oracle_files[@]} | Modo: $MODE | Profundidade: $DEPTH\033[0m"
if [ "$DRY_RUN" = true ]; then
    echo -e "\033[33m Modo: DRY-RUN (simulação local sem chamadas ao LLM)\033[0m"
else
    echo -e "\033[32m Provedor: $PROVIDER | Endpoint: $LLM_BASE_URL\033[0m"
    echo -e "\033[32m Modelo: $LLM_MODEL | Temp: $LLM_TEMPERATURE\033[0m"
fi
if [ -n "$ID" ]; then
    echo -e "\033[33m Filtrando apenas o caso: $ID\033[0m"
fi
echo -e "\033[36m==========================================================\033[0m"

# Garante restauração limpa do repositório joda-time em interrupção
cleanup_review() {
    if [ -d "$JODA_DIR/.git" ]; then
        (cd "$JODA_DIR" && git reset --hard HEAD >/dev/null 2>&1 && git clean -fd >/dev/null 2>&1) || true
    fi
}
trap cleanup_review EXIT INT TERM

# 5. Itera sobre cada caso aplicando o patch e executando o Java CLI
for file in "${oracle_files[@]}"; do
    case_id=$(basename "$file" .json)
    patch_file="$PATCHES_DIR/$case_id.patch"

    # Extrai o título se possível
    title=$(grep -o '"title"[^,]*' "$file" | head -1 | sed 's/"title"[[:space:]]*:[[:space:]]*"//;s/"//' || echo "")
    if [ -z "$title" ]; then title="$case_id"; fi

    echo ""
    echo -e "\033[33m>>> Processando [$case_id]: $title <<<\033[0m"

    if [ ! -f "$patch_file" ]; then
        echo -e "\033[33m[AVISO] Patch não encontrado: $patch_file. Pulando...\033[0m"
        continue
    fi

    cd "$JODA_DIR"
    git reset --hard HEAD --quiet
    git clean -fd --quiet
    base=$(git rev-parse HEAD)

    git apply "$patch_file"
    git add -u
    git commit -m "HEAD: Mutation for $case_id" --quiet
    head=$(git rev-parse HEAD)

    output_dir="$ROOT/$OUTPUT_ROOT/$case_id"
    mkdir -p "$output_dir"

    cd "$ROOT"
    cmd=(java -jar "$JAR_PATH" review \
        --repo "data/joda-time" \
        --base "$base" \
        --head "$head" \
        --mode "$MODE" \
        --depth "$DEPTH" \
        --output "$output_dir")

    if [ "$DRY_RUN" = true ]; then
        cmd+=("--dry-run")
    fi

    "${cmd[@]}"

    cp -f "$file" "$output_dir/oracle.json"
    echo -e "\033[32mConcluído $case_id -> $output_dir\033[0m"

    cd "$JODA_DIR"
    git reset --hard "$base" --quiet
    git clean -fd --quiet
    cd "$ROOT"
done

echo ""
echo -e "\033[32m==========================================================\033[0m"
echo -e "\033[32m Execução concluída com sucesso!\033[0m"
echo -e "\033[32m Resultados em: output/benchmark/\033[0m"
if [ "$DRY_RUN" = false ]; then
    echo " - review-c1.json (Comentários da condição diff-only)"
    echo " - review-c2.json (Comentários da condição diff + CIA)"
    echo " - report.md      (Relatório comparativo consolidado)"
else
    echo " - prompt-c1.txt  (Prompt diff-only gerado)"
    echo " - prompt-c2.txt  (Prompt diff + CIA gerado com chamadores)"
    echo " - report.md      (Relatório da análise estática)"
fi
echo -e "\033[32m==========================================================\033[0m"
