#!/usr/bin/env bash
# ==============================================================================
# ImpactReview: Gerador de Patches e Oráculos via LLM com Auto-Validação Git
#
# Uso:
#   ./scripts/generate-patches.sh -i PR-01        # Regenera apenas o PR-01
#   ./scripts/generate-patches.sh -l 1           # Gera o Lote 1 (PR-01 a PR-04)
#   ./scripts/generate-patches.sh --no-validate  # Não executa validação ao final
# ==============================================================================
set -eo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SCRIPT_PY="$ROOT/scripts/generate-patches.py"

if [ ! -f "$SCRIPT_PY" ]; then
    echo -e "\033[31m[ERRO] Script scripts/generate-patches.py não encontrado.\033[0m"
    exit 1
fi

python3 "$SCRIPT_PY" "$@"
