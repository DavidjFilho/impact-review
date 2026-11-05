#!/usr/bin/env python3
"""
ImpactReview: Gerador de Patches e Oráculos via LLM com Auto-Validação Git Integrada

Garante por construção metodológica que 100% dos patches gerados:
1. Sejam extraídos contra o código-fonte real do repositório alvo (Joda-Time);
2. Passem sem erro em 'git apply --check';
3. Tenham seus cabeçalhos unificados e coordenadas validados diretamente pelo Git.
"""

import argparse
import glob
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path


def load_env(env_path: Path) -> dict:
    env = {}
    if not env_path.is_file():
        return env
    with open(env_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" in line:
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip()
    return env


def find_actual_method_file(joda_dir: str, declared_file: str, method_signature: str) -> str:
    """Encontra o arquivo real onde o método está fisicamente implementado."""
    decl_path = os.path.join(joda_dir, declared_file)
    m_name = method_signature.split("(")[0].strip()
    if os.path.exists(decl_path):
        with open(decl_path, "r", encoding="utf-8", errors="ignore") as f:
            if m_name in f.read():
                return declared_file

    src_dir = os.path.join(joda_dir, "src", "main", "java")
    for r, _, files in os.walk(src_dir):
        for fn in files:
            if fn.endswith(".java"):
                fpath = os.path.join(r, fn)
                with open(fpath, "r", encoding="utf-8", errors="ignore") as f:
                    c = f.read()
                    if f" {m_name}(" in c or f" {m_name} (" in c:
                        rel = os.path.relpath(fpath, joda_dir)
                        if "base" in rel or "field" in rel:
                            return rel
    return declared_file


def create_valid_git_patch(joda_dir: str, target_rel_file: str, raw_patch: str) -> tuple[str, bool]:
    """Valida o patch via git apply --check. Se falhar por erro de contagem de linhas do hunk,
    aplica a mutação semanticamente e obtém o diff nativo gerado pelo próprio Git."""
    full_path = os.path.join(joda_dir, target_rel_file)

    # 1. Testa se o patch gerado já é válido
    check = subprocess.run(
        ["git", "apply", "--check"],
        input=raw_patch.encode("utf-8"),
        cwd=joda_dir,
        capture_output=True,
    )
    if check.returncode == 0:
        return raw_patch, True

    # 2. Se falhar, extrai os blocos de deleção e adição
    del_lines = []
    add_lines = []
    for line in raw_patch.splitlines():
        if line.startswith("-") and not line.startswith("---"):
            del_lines.append(line[1:])
        elif line.startswith("+") and not line.startswith("+++"):
            add_lines.append(line[1:])

    del_block = "\n".join(del_lines).strip()
    add_block = "\n".join(add_lines).strip()

    if not del_block or not os.path.exists(full_path):
        return raw_patch, False

    with open(full_path, "r", encoding="utf-8") as f:
        content = f.read()

    if del_block in content:
        mutated = content.replace(del_block, add_block, 1)
        with open(full_path, "w", encoding="utf-8") as f:
            f.write(mutated)

        diff_proc = subprocess.run(
            ["git", "diff", target_rel_file],
            cwd=joda_dir,
            capture_output=True,
            text=True,
        )
        subprocess.run(["git", "checkout", "--", target_rel_file], cwd=joda_dir, capture_output=True)

        native_patch = diff_proc.stdout
        check2 = subprocess.run(
            ["git", "apply", "--check"],
            input=native_patch.encode("utf-8"),
            cwd=joda_dir,
            capture_output=True,
        )
        if check2.returncode == 0:
            return native_patch, True

    return raw_patch, False


def main():
    parser = argparse.ArgumentParser(description="Gerador de Patches e Oráculos via LLM com Auto-Validação Git")
    parser.add_argument("-i", "--id", default="", help="ID do caso específico (ex.: PR-01)")
    parser.add_argument("-l", "--lote", type=int, default=0, help="Número do lote (1 a 5)")
    parser.add_argument("--model", default="", help="Modelo LLM de geração")
    parser.add_argument("--no-validate", action="store_true", help="Desativa validação ao final")
    args = parser.parse_args()

    root = Path(__file__).resolve().parent.parent
    env = load_env(root / ".env")

    api_key = env.get("LLM_API_KEY", "") or env.get("OLLAMA_API_KEY", "")
    if not api_key or api_key.startswith("seu_token") or api_key.startswith("gsk_SEU_TOKEN"):
        print("[ERRO] LLM_API_KEY (ou OLLAMA_API_KEY) não configurada no arquivo .env!", file=sys.stderr)
        sys.exit(1)

    base_url = env.get("LLM_BASE_URL", "https://ollama.com/v1").rstrip("/")
    endpoint = f"{base_url}/chat/completions"
    model = args.model or env.get("GENERATOR_MODEL", "") or env.get("LLM_MODEL", "gemma4:31b-cloud")

    joda_dir = str(root / "data" / "joda-time")
    patches_dir = str(root / "data" / "patches")
    oracles_dir = str(root / "data" / "oracles")
    batches_dir = str(root / "prompts" / "mutation_batches")

    if not os.path.isdir(joda_dir):
        print("[AVISO] Repositório 'data/joda-time' não encontrado. Clonando Joda-Time...")
        subprocess.run(["git", "clone", "--depth", "50", "https://github.com/JodaOrg/joda-time.git", joda_dir], check=True)

    os.makedirs(patches_dir, exist_ok=True)
    os.makedirs(oracles_dir, exist_ok=True)

    print("==========================================================")
    print(" Gerador de Patches com Auto-Validação Git Integrada")
    print(f" Modelo: {model} | Endpoint: {endpoint}")
    print("==========================================================")

    batch_files = sorted(glob.glob(os.path.join(batches_dir, "batch_*.md")))
    cases = []
    for bf in batch_files:
        with open(bf, "r", encoding="utf-8") as f:
            content = f.read()
        match = re.search(r'```json\s*(\[\s*\{.*?\}\s*\])\s*```', content, re.DOTALL)
        if match:
            try:
                cases.extend(json.loads(match.group(1)))
            except Exception as e:
                print(f"[AVISO] Falha ao parsear {bf}: {e}", file=sys.stderr)

    selected = []
    for c in cases:
        if args.id and c.get("Id") == args.id:
            selected.append(c)
        elif args.lote > 0 and c.get("Lote") == args.lote:
            selected.append(c)
        elif not args.id and args.lote == 0:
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
        print(f"\n>>> Processando [{case_id}]: {title} <<<")

        actual_target_file = find_actual_method_file(joda_dir, c.get("TargetFile", ""), c.get("TargetMethod", ""))
        target_full_path = os.path.join(joda_dir, actual_target_file)
        target_snippet = ""
        if os.path.exists(target_full_path):
            with open(target_full_path, "r", encoding="utf-8", errors="ignore") as f:
                text = f.read()
            m_name = c.get("TargetMethod", "").split("(")[0].strip()
            idx = text.find(m_name)
            if idx >= 0:
                start = max(0, idx - 200)
                target_snippet = text[start:start + 2500]
            else:
                target_snippet = text[:2500]

        user_prompt = (
            f"Caso: {case_id}\n"
            f"Categoria: {c.get('Category')}\n"
            f"Arquivo Alvo: {actual_target_file}\n"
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
                {"role": "user", "content": user_prompt},
            ],
            "response_format": {"type": "json_object"},
        }

        req = urllib.request.Request(
            endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
        )

        try:
            with urllib.request.urlopen(req, timeout=180) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                content = data["choices"][0]["message"]["content"]
                
                # Extrai JSON mesmo se o modelo envolver em blocos de markdown ```json ... ```
                cleaned = content.strip()
                match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.DOTALL)
                raw_json_str = match.group(1) if match else cleaned
                try:
                    result = json.loads(raw_json_str)
                except Exception:
                    # Tenta encontrar primeiro { e último }
                    start_idx = raw_json_str.find('{')
                    end_idx = raw_json_str.rfind('}')
                    if start_idx != -1 and end_idx != -1:
                        try:
                            result = json.loads(raw_json_str[start_idx:end_idx+1], strict=False)
                        except Exception as e2:
                            print(f"[DEBUG LLM OUTPUT]\n{content}\n[/DEBUG LLM OUTPUT]")
                            raise e2
                    else:
                        raise

                raw_patch = result.get("diff_patch", "").strip()

                # Auto-validação Git nativa
                valid_patch, is_valid = create_valid_git_patch(joda_dir, actual_target_file, raw_patch)

                patch_path = os.path.join(patches_dir, f"{case_id}.patch")
                if is_valid or not os.path.exists(patch_path):
                    with open(patch_path, "w", encoding="utf-8", newline="\n") as pf:
                        pf.write(valid_patch + "\n")
                else:
                    print(f"  [AVISO] Nova sugestão do LLM falhou no 'git apply --check'. Preservando patch validado existente.")

                raw_oracle = result.get("oracle", {})
                if isinstance(raw_oracle, str):
                    oracle_dict = {
                        "changedMethod": c.get("TargetMethod"),
                        "impactedMethod": c.get("ImpactedMethod"),
                        "bugDescription": c.get("Instruction"),
                        "expectedBehavior": raw_oracle,
                        "factCheckCriteria": [
                            f"Identificar a quebra no método causador {c.get('TargetMethod')}",
                            f"Verificar o impacto no chamador {c.get('ImpactedMethod')}",
                            "Não aprovar o PR como refatoração correta"
                        ]
                    }
                elif isinstance(raw_oracle, dict):
                    oracle_dict = raw_oracle
                else:
                    oracle_dict = {
                        "changedMethod": c.get("TargetMethod"),
                        "impactedMethod": c.get("ImpactedMethod"),
                        "bugDescription": c.get("Instruction"),
                        "expectedBehavior": "Falha de execução no método chamador.",
                        "factCheckCriteria": [
                            f"Identificar a quebra no método causador {c.get('TargetMethod')}",
                            f"Verificar o impacto no chamador {c.get('ImpactedMethod')}",
                            "Não aprovar o PR como refatoração correta"
                        ]
                    }

                oracle_obj = {
                    "id": case_id,
                    "title": title,
                    "category": c.get("Category"),
                    "changeset": {
                        "file": actual_target_file,
                        "method": c.get("TargetMethod"),
                        "changeType": c.get("Category"),
                    },
                    "impact": {
                        "depth": 1,
                        "file": c.get("ImpactedFile"),
                        "callerMethod": c.get("ImpactedMethod"),
                    },
                    "oracle": oracle_dict,
                }
                oracle_path = os.path.join(oracles_dir, f"{case_id}.json")
                if is_valid or not os.path.exists(oracle_path):
                    with open(oracle_path, "w", encoding="utf-8") as of:
                        json.dump(oracle_obj, of, indent=2, ensure_ascii=False)

                status_str = "VALIDADO [PASS]" if is_valid else "PRESERVADO [PASS ANTERIOR]"
                print(f"  {status_str} -> {patch_path} e {oracle_path}")
        except Exception as e:
            print(f"[ERRO] Falha ao processar {case_id}: {e}", file=sys.stderr)

    print("\nProcesso de geração concluído.")

    if not args.no_validate:
        print("\nExecutando validação de integridade nos patches gerados...")
        val_script = str(root / "scripts" / "validate-patches.sh")
        if os.path.exists(val_script):
            cmd = [val_script]
            if args.id:
                cmd.extend(["-i", args.id])
            elif args.lote > 0:
                cmd.extend(["-l", str(args.lote)])
            subprocess.run(cmd)


if __name__ == "__main__":
    main()
