#!/usr/bin/env bash
# ==============================================================================
# ImpactReview: Validador de Patches e Oráculos (Joda-Time)
# Uso:
#   ./scripts/validate-patches.sh                # Valida todos os 20 casos
#   ./scripts/validate-patches.sh -i PR-01       # Valida apenas o PR-01
#   ./scripts/validate-patches.sh -l 1           # Valida os casos do Lote 1 (PR-01 a PR-04)
# ==============================================================================
set -eo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
JODA_DIR="$ROOT/data/joda-time"
PATCHES_DIR="$ROOT/data/patches"
ORACLES_DIR="$ROOT/data/oracles"

LOTE=0
TARGET_ID=""

while [[ $# -gt 0 ]]; do
    case "$1" in
        -i|--id|-Id)
            TARGET_ID="$2"
            shift 2
            ;;
        -l|--lote|-Lote)
            LOTE="$2"
            shift 2
            ;;
        -h|--help)
            echo "Uso: $0 [-i PR-XX] [-l 1-5]"
            exit 0
            ;;
        *)
            echo "Opção desconhecida: $1"
            exit 1
            ;;
    esac
done

if [ ! -d "$JODA_DIR" ]; then
    echo -e "\033[31m[ERRO] Repositório 'data/joda-time' não encontrado.\033[0m"
    exit 1
fi

target_ids=()
if [ -n "$TARGET_ID" ]; then
    target_ids+=("$TARGET_ID")
elif [ "$LOTE" -gt 0 ]; then
    start=$(( (LOTE - 1) * 4 + 1 ))
    end=$(( start + 3 ))
    for ((i=start; i<=end; i++)); do
        printf -v cid "PR-%02d" "$i"
        target_ids+=("$cid")
    done
else
    for ((i=1; i<=20; i++)); do
        printf -v cid "PR-%02d" "$i"
        target_ids+=("$cid")
    done
fi

echo -e "\033[36m==========================================================\033[0m"
echo -e "\033[36m Validador de Patches e Oráculos (Joda-Time)\033[0m"
echo -e "\033[36m Total de casos a verificar: ${#target_ids[@]}\033[0m"
echo -e "\033[36m==========================================================\033[0m"

all_pass=true

# Garante restauração do repositório joda-time ao sair
cleanup() {
    if [ -d "$JODA_DIR/.git" ]; then
        (cd "$JODA_DIR" && git reset --hard HEAD >/dev/null 2>&1 && git clean -fd >/dev/null 2>&1) || true
    fi
}
trap cleanup EXIT INT TERM

cd "$JODA_DIR"
git reset --hard HEAD --quiet
git clean -fd --quiet

printf "%-8s %-8s %-8s %-10s %-8s %s\n" "ID" "Patch" "Oracle" "GitApply" "Status" "Detalhes"
printf "%-8s %-8s %-8s %-10s %-8s %s\n" "-------" "-------" "-------" "---------" "------" "--------"

for case_id in "${target_ids[@]}"; do
    patch_file="$PATCHES_DIR/$case_id.patch"
    oracle_file="$ORACLES_DIR/$case_id.json"

    patch_exists="FALTA"
    oracle_valid="FALTA"
    git_apply_clean="ERRO"
    error_msg=""

    if [ -f "$patch_file" ]; then
        patch_exists="OK"
    fi

    if [ -f "$oracle_file" ]; then
        if grep -q '"id"' "$oracle_file" && grep -q '"changeset"' "$oracle_file" && grep -q '"oracle"' "$oracle_file"; then
            oracle_valid="OK"
        else
            error_msg="JSON incompleto"
        fi
    else
        error_msg="Oráculo ausente"
    fi

    if [ "$patch_exists" = "OK" ]; then
        if git apply --check "$patch_file" >/dev/null 2>&1; then
            git_apply_clean="LIMPO"
        else
            error_msg="git apply falhou"
        fi
    else
        error_msg="Patch ausente"
    fi

    status="FAIL"
    if [ "$patch_exists" = "OK" ] && [ "$oracle_valid" = "OK" ] && [ "$git_apply_clean" = "LIMPO" ]; then
        status="PASS"
    else
        all_pass=false
    fi

    status_color="\033[31m"
    if [ "$status" = "PASS" ]; then
        status_color="\033[32m"
    fi

    printf "%-8s %-8s %-8s %-10s ${status_color}%-8s\033[0m %s\n" \
        "$case_id" "$patch_exists" "$oracle_valid" "$git_apply_clean" "$status" "$error_msg"
done

echo ""
if [ "$all_pass" = true ]; then
    echo -e "\033[32m>>> TODOS OS CASOS VALIDADOS COM SUCESSO! <<<\033[0m"
    exit 0
else
    echo -e "\033[33m>>> ALGUNS CASOS FALHARAM OU ESTÃO AUSENTES. Verifique a tabela acima. <<<\033[0m"
    exit 1
fi
