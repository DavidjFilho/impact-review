#!/usr/bin/env bash
# ==============================================================================
# ImpactReview: Executor de Avaliação LLM-as-a-Judge (Pointwise com Gemini 3.1 Pro)
#
# Uso:
#   ./scripts/evaluate-reviews.sh -i PR-01           # Avalia apenas o caso PR-01
#   ./scripts/evaluate-reviews.sh                   # Avalia todos os casos no benchmark
#   ./scripts/evaluate-reviews.sh --dry-run         # Executa em modo de simulação local
#   ./scripts/evaluate-reviews.sh --force           # Força reavaliação sobrescrevendo arquivos
# ==============================================================================
set -eo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SCRIPT_PY="$ROOT/scripts/evaluate-reviews.py"

if [ ! -f "$SCRIPT_PY" ]; then
    echo -e "\033[31m[ERRO] Script scripts/evaluate-reviews.py não encontrado.\033[0m"
    exit 1
fi

python3 "$SCRIPT_PY" "$@"
