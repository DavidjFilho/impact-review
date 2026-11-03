#!/usr/bin/env bash
# ==============================================================================
# ImpactReview: Gerador de Patches e Oráculos via LLM (Ollama Cloud / OpenAI)
#
# Uso:
#   ./scripts/generate-patches.sh -i PR-01        # Regenera apenas o PR-01
#   ./scripts/generate-patches.sh -l 1           # Gera o Lote 1 (PR-01 a PR-04)
#   ./scripts/generate-patches.sh --validate     # Executa validação após gerar
# ==============================================================================
set -eo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="$ROOT/.env"
JODA_DIR="$ROOT/data/joda-time"
PATCHES_DIR="$ROOT/data/patches"
ORACLES_DIR="$ROOT/data/oracles"
BATCHES_DIR="$ROOT/prompts/mutation_batches"

LOTE=0
TARGET_ID=""
MODEL=""
VALIDATE=false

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
        --model|-Model)
            MODEL="$2"
            shift 2
            ;;
        -v|--validate|-Validate)
            VALIDATE=true
            shift
            ;;
        -h|--help)
            echo "Uso: $0 [-i PR-XX] [-l 1-5] [--model modelo] [--validate]"
            exit 0
            ;;
        *)
            echo "Opção desconhecida: $1"
            exit 1
            ;;
    esac
done

# 1. Carrega o arquivo .env se existir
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

if [ -z "${LLM_API_KEY:-}" ] || [[ "$LLM_API_KEY" =~ ^gsk_SEU_TOKEN|^seu_token ]]; then
    echo ""
    echo -e "\033[31mERRO: LLM_API_KEY não encontrada no arquivo .env!\033[0m"
    echo -e "\033[33mDefina LLM_API_KEY no arquivo .env antes de executar este script.\033[0m"
    echo ""
    exit 1
fi

BASE_URL="${LLM_BASE_URL:-https://ollama.com/v1}"
ENDPOINT="${BASE_URL%/}/chat/completions"

if [ -z "$MODEL" ]; then
    MODEL="${LLM_MODEL:-gemma4:31b-cloud}"
fi

mkdir -p "$PATCHES_DIR" "$ORACLES_DIR"

echo -e "\033[36m==========================================================\033[0m"
echo -e "\033[36m Gerador de Patches (Ollama Cloud / OpenAI API)\033[0m"
echo -e "\033[36m Modelo: $MODEL | Endpoint: $ENDPOINT\033[0m"
echo -e "\033[36m==========================================================\033[0m"

# Script auxiliar em python para parsing dos lotes e requisição
python3 - << EOF
import os, sys, glob, json, re, urllib.request, urllib.error

root = "$ROOT"
patches_dir = "$PATCHES_DIR"
oracles_dir = "$ORACLES_DIR"
batches_dir = "$BATCHES_DIR"
joda_dir = "$JODA_DIR"
target_id = "$TARGET_ID"
target_lote = int("$LOTE")
model = "$MODEL"
endpoint = "$ENDPOINT"
api_key = os.environ.get("LLM_API_KEY", "")

# 1. Coleta casos dos lotes
batch_files = sorted(glob.glob(os.path.join(batches_dir, "batch_*.md")))
cases = []
for bf in batch_files:
    content = open(bf, "r", encoding="utf-8").read()
    match = re.search(r'```json\s*(\[\s*\{.*?\}\s*\])\s*```', content, re.DOTALL)
    if match:
        try:
            batch_cases = json.loads(match.group(1))
            cases.extend(batch_cases)
        except Exception as e:
            print(f"[AVISO] Falha ao parsear {bf}: {e}", file=sys.stderr)

selected = []
for c in cases:
    if target_id and c.get("Id") == target_id:
        selected.append(c)
    elif target_lote > 0 and c.get("Lote") == target_lote:
        selected.append(c)
    elif not target_id and target_lote == 0:
        selected.append(c)

if not selected:
    print("Nenhum caso selecionado.", file=sys.stderr)
    sys.exit(0)

print(f"Total de casos a processar: {len(selected)}")

system_prompt = (
    "Você é um pesquisador sênior em Engenharia de Software gerando mutações de código (patches) e oráculos no Joda-Time.\n"
    "Regras mandatórias:\n"
    "1. Altere EXATAMENTE 1 método em 1 único arquivo Java.\n"
    "2. A assinatura e tipagem pública devem ser preservadas para o código compilar normalmente.\n"
    "3. A alteração deve parecer plausível e sem erros de sintaxe no diff isolado, mas quebrar o contrato exigido pelo método chamador fora do diff.\n"
    "4. O patch deve ser no formato padrão 'diff --git a/... b/...' contendo '--- a/...', '+++ b/...' e blocos '@@ ... @@'.\n"
    "5. O oráculo deve descrever detalhadamente o mecanismo da quebra e os critérios de fact-checking para um LLM juiz.\n"
    "Responda EXCLUSIVAMENTE em formato JSON com campos: 'diff_patch' e 'oracle'."
)

for c in selected:
    case_id = c.get("Id")
    title = c.get("Title", "")
    print(f"\n>>> Gerando [{case_id}]: {title} <<<")

    target_file = os.path.join(joda_dir, c.get("TargetFile", ""))
    target_snippet = ""
    if os.path.exists(target_file):
        text = open(target_file, "r", encoding="utf-8", errors="ignore").read()
        m_name = c.get("TargetMethod", "").split("(")[0]
        idx = text.find(m_name)
        if idx >= 0:
            start = max(0, idx - 200)
            target_snippet = text[start:start + 2500]
        else:
            target_snippet = text[:2500]

    user_prompt = (
        f"Caso: {case_id}\n"
        f"Categoria: {c.get('Category')}\n"
        f"Arquivo Alvo: {c.get('TargetFile')}\n"
        f"Método Alvo: {c.get('TargetMethod')}\n"
        f"Arquivo Impactado: {c.get('ImpactedFile')}\n"
        f"Método Impactado: {c.get('ImpactedMethod')}\n"
        f"Instrução da Mutação: {c.get('Instruction')}\n\n"
        f"Trecho Real do Código Alvo:\n```java\n{target_snippet}\n```\n"
    )

    payload = {
        "model": model,
        "temperature": 0.2,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ],
        "response_format": {"type": "json_object"}
    }

    req = urllib.request.Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
    )

    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            content = data["choices"][0]["message"]["content"]
            result = json.loads(content)

            # Grava patch
            patch_content = result.get("diff_patch", "").strip()
            patch_path = os.path.join(patches_dir, f"{case_id}.patch")
            with open(patch_path, "w", encoding="utf-8", newline="\n") as pf:
                pf.write(patch_content + "\n")

            # Grava oraculo
            oracle_obj = {
                "id": case_id,
                "title": title,
                "category": c.get("Category"),
                "changeset": {
                    "file": c.get("TargetFile"),
                    "method": c.get("TargetMethod"),
                    "changeType": c.get("Category")
                },
                "impact": {
                    "depth": 1,
                    "file": c.get("ImpactedFile"),
                    "callerMethod": c.get("ImpactedMethod")
                },
                "oracle": result.get("oracle", {})
            }
            oracle_path = os.path.join(oracles_dir, f"{case_id}.json")
            with open(oracle_path, "w", encoding="utf-8") as of:
                json.dump(oracle_obj, of, indent=2, ensure_ascii=False)

            print(f"Salvo: {patch_path} e {oracle_path}")
    except Exception as e:
        print(f"[ERRO] Falha ao processar {case_id}: {e}", file=sys.stderr)

print("\nProcesso concluído.")
EOF

if [ "$VALIDATE" = true ]; then
    echo ""
    "$ROOT/scripts/validate-patches.sh" ${TARGET_ID:+-i "$TARGET_ID"} ${LOTE:+-l "$LOTE"}
fi
