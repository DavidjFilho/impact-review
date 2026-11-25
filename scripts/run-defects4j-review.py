#!/usr/bin/env python3
"""
Executor de revisoes experimentais (C1 vs. C2) do ImpactReview sobre os casos
fixados em `output/defects4j-experiment/dataset-50.json`.

Caracteristicas:
- Le o manifesto oficial (`dataset-50.json`), preservando ordem e estratificacao.
- Permite filtrar por --case, --project, --density (low|medium|high) ou --limit.
- Retomavel e seguro: pula casos que ja possuem review-c1.json e review-c2.json
  parseados com sucesso (a menos que --force seja informado).
- Copia o oracle.json oficial para cada pasta de caso, deixando-a autocontida
  para `scripts/evaluate-reviews.py`.
- Grava logs individuais (`review-run.log`) e manifesto de execucao (`run-manifest.json`).
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATASET = PROJECT_ROOT / "output" / "defects4j-experiment" / "dataset-50.json"
DEFAULT_JAR = PROJECT_ROOT / "target" / "impact-review.jar"
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "output" / "defects4j-experiment" / "runs" / "run-1"


def load_env_file(env_path: Path) -> dict[str, str]:
    loaded: dict[str, str] = {}
    if not env_path.is_file():
        return loaded
    for raw in env_path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        loaded[key.strip()] = val.strip().strip('"').strip("'")
    return loaded


def is_review_complete(case_out: Path, mode: str) -> bool:
    required: list[Path] = []
    if mode in ("both", "diff"):
        required.append(case_out / "review-c1.json")
    if mode in ("both", "cia"):
        required.append(case_out / "review-c2.json")
    for path in required:
        if not path.is_file():
            return False
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if not data.get("parsed", False):
                return False
        except Exception:  # noqa: BLE001
            return False
    return True


def configure_llm_env(
    base_env: dict[str, str],
    dotenv: dict[str, str],
    provider: str,
    model_arg: str,
    temperature_arg: float | None,
    dry_run: bool,
) -> tuple[dict[str, str], dict[str, str]]:
    env = dict(base_env)
    for k, v in dotenv.items():
        env.setdefault(k, v)

    meta: dict[str, str] = {"provider": provider, "model": "dry-run", "base_url": "", "temperature": "0.1"}
    if dry_run:
        return env, meta

    if provider == "gemini":
        api_key = env.get("GEMINI_API_KEY") or env.get("GOOGLE_API_KEY") or ""
        if not api_key or api_key.startswith(("AIzaSy_SEU_TOKEN", "seu_token")):
            raise RuntimeError("GEMINI_API_KEY nao configurada no .env.")
        base_url = "https://generativelanguage.googleapis.com/v1beta/openai"
        model = model_arg or env.get("GEMINI_MODEL") or "gemini-3.1-pro-preview"
        temp = str(temperature_arg if temperature_arg is not None else env.get("LLM_TEMPERATURE", "0.1"))
        env["LLM_BASE_URL"] = base_url
        env["LLM_API_KEY"] = api_key
        env["OLLAMA_API_KEY"] = api_key
        env["LLM_MODEL"] = model
        env["REVIEWER_MODEL"] = model
        env["LLM_TEMPERATURE"] = temp
    else:
        base_url = env.get("REVIEWER_BASE_URL") or env.get("LLM_BASE_URL") or "https://ollama.com/v1"
        api_key = env.get("REVIEWER_API_KEY") or env.get("LLM_API_KEY") or env.get("OLLAMA_API_KEY") or ""
        if not api_key or api_key.startswith(("seu_token", "gsk_")):
            raise RuntimeError("LLM_API_KEY / REVIEWER_API_KEY nao configurada no .env.")
        model = model_arg or env.get("REVIEWER_MODEL") or env.get("LLM_MODEL") or "gpt-oss:120b"
        temp = str(
            temperature_arg
            if temperature_arg is not None
            else env.get("REVIEWER_TEMPERATURE", env.get("LLM_TEMPERATURE", "0.1"))
        )
        env["LLM_BASE_URL"] = base_url
        env["REVIEWER_BASE_URL"] = base_url
        env["LLM_API_KEY"] = api_key
        env["REVIEWER_API_KEY"] = api_key
        env["OLLAMA_API_KEY"] = api_key
        env["LLM_MODEL"] = model
        env["REVIEWER_MODEL"] = model
        env["LLM_TEMPERATURE"] = temp
        env["REVIEWER_TEMPERATURE"] = temp

    meta = {"provider": provider, "model": model, "base_url": base_url, "temperature": temp}
    return env, meta


def read_review_status(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {"exists": False, "parsed": False, "comments": 0, "error": None}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return {
            "exists": True,
            "parsed": bool(data.get("parsed", False)),
            "comments": len(data.get("comments") or []),
            "error": data.get("error"),
        }
    except Exception as exc:  # noqa: BLE001
        return {"exists": True, "parsed": False, "comments": 0, "error": str(exc)}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Executa revisoes C1 vs. C2 sobre a amostra oficial Defects4J (dataset-50.json)."
    )
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET, help="Caminho para dataset-50.json.")
    parser.add_argument("--jar", type=Path, default=DEFAULT_JAR, help="Caminho para target/impact-review.jar.")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR, help="Diretorio de saida da rodada.")
    parser.add_argument("--case", action="append", dest="cases", help="Filtrar caso(s) especifico(s), ex.: Time-10.")
    parser.add_argument("--project", action="append", dest="projects", help="Filtrar projeto(s), ex.: Time, Csv.")
    parser.add_argument(
        "--density",
        choices=["low", "medium", "high"],
        action="append",
        dest="densities",
        help="Filtrar estrato(s) de densidade de chamadores.",
    )
    parser.add_argument("--limit", type=int, default=0, help="Limitar execucao aos primeiros N casos filtrados.")
    parser.add_argument("--mode", choices=["both", "diff", "cia"], default="both")
    parser.add_argument("--depth", type=int, default=1)
    parser.add_argument("--provider", choices=["ollama", "gemini"], default="ollama")
    parser.add_argument("--model", default="", help="Sobrescreve o modelo revisor do .env.")
    parser.add_argument("--temperature", type=float, default=None, help="Sobrescreve a temperatura do .env.")
    parser.add_argument("--dry-run", action="store_true", help="Executa sem chamar a API do LLM.")
    parser.add_argument("--force", action="store_true", help="Reexecuta mesmo se review-c*.json ja existirem validos.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    dataset_path = args.dataset.resolve()
    jar_path = args.jar.resolve()
    output_dir = args.output_dir.resolve()

    if not dataset_path.is_file():
        print(f"[ERRO] Dataset nao encontrado: {dataset_path}", file=sys.stderr)
        return 1
    if not jar_path.is_file():
        print(f"[ERRO] JAR nao encontrado: {jar_path}. Execute 'mvn clean package'.", file=sys.stderr)
        return 1

    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))
    oracles_dir = dataset_path.parent / "oracles"
    cases: list[dict[str, Any]] = list(dataset.get("cases", []))

    if args.cases:
        wanted = set(args.cases)
        cases = [c for c in cases if c["case_id"] in wanted]
    if args.projects:
        wanted_p = {p.lower() for p in args.projects}
        cases = [c for c in cases if c["project"].lower() in wanted_p]
    if args.densities:
        wanted_d = set(args.densities)
        cases = [c for c in cases if c["stratification"]["caller_density"] in wanted_d]
    if args.limit and args.limit > 0:
        cases = cases[: args.limit]

    if not cases:
        print("[AVISO] Nenhum caso corresponde aos filtros informados.")
        return 0

    dotenv = load_env_file(PROJECT_ROOT / ".env")
    try:
        proc_env, llm_meta = configure_llm_env(
            dict(os.environ), dotenv, args.provider, args.model, args.temperature, args.dry_run
        )
    except RuntimeError as exc:
        print(f"[ERRO] {exc}", file=sys.stderr)
        return 1

    output_dir.mkdir(parents=True, exist_ok=True)
    print("==========================================================")
    print(" ImpactReview: Executor Defects4J (C1 vs. C2)")
    print(f" Dataset   : {dataset_path.name} ({len(cases)} caso(s) selecionados)")
    print(f" Saida     : {output_dir}")
    print(f" Modo/Prof : {args.mode} / depth={args.depth} | dry_run={args.dry_run}")
    if not args.dry_run:
        print(f" Revisor   : {llm_meta['provider']} | {llm_meta['model']} (T={llm_meta['temperature']})")
    print("==========================================================")

    manifest_path = output_dir / "run-manifest.json"
    existing_records: dict[str, dict[str, Any]] = {}
    if manifest_path.is_file():
        try:
            prev = json.loads(manifest_path.read_text(encoding="utf-8"))
            for item in prev.get("cases", []):
                if "case_id" in item:
                    existing_records[item["case_id"]] = item
        except json.JSONDecodeError:
            pass

    failures = 0
    for idx, case in enumerate(cases, start=1):
        case_id = case["case_id"]
        density = case["stratification"]["caller_density"]
        case_repo = (PROJECT_ROOT / case["paths"]["case_dir"]).resolve()
        case_out = output_dir / case_id
        case_out.mkdir(parents=True, exist_ok=True)

        oracle_src = oracles_dir / f"{case_id}.json"
        if oracle_src.is_file():
            shutil.copy2(oracle_src, case_out / "oracle.json")
        else:
            (case_out / "oracle.json").write_text(
                json.dumps(case, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
            )

        if not args.dry_run and not args.force and is_review_complete(case_out, args.mode):
            c1 = read_review_status(case_out / "review-c1.json")
            c2 = read_review_status(case_out / "review-c2.json")
            print(f"[{idx:>2}/{len(cases)}] [SKIP] {case_id:<15} density={density:<6} (reviews ja existentes)")
            existing_records[case_id] = {
                "case_id": case_id,
                "project": case["project"],
                "caller_density": density,
                "status": "skipped_existing",
                "c1": c1,
                "c2": c2,
                "updated_at_utc": datetime.now(timezone.utc).isoformat(),
            }
            continue

        if not case_repo.is_dir():
            failures += 1
            print(f"[{idx:>2}/{len(cases)}] [FAIL] {case_id:<15} repositorio ausente: {case_repo}", file=sys.stderr)
            existing_records[case_id] = {
                "case_id": case_id,
                "project": case["project"],
                "caller_density": density,
                "status": "failed",
                "error": f"Repositorio ausente: {case_repo}",
                "updated_at_utc": datetime.now(timezone.utc).isoformat(),
            }
            continue

        cmd = [
            "java",
            "-jar",
            str(jar_path),
            "review",
            "--repo",
            str(case_repo),
            "--base",
            "HEAD~1",
            "--head",
            "HEAD",
            "--mode",
            args.mode,
            "--depth",
            str(args.depth),
            "--output",
            str(case_out),
        ]
        if args.dry_run:
            cmd.append("--dry-run")

        start = time.monotonic()
        proc = subprocess.run(cmd, env=proc_env, text=True, capture_output=True, check=False)
        elapsed = round(time.monotonic() - start, 2)

        log_text = (proc.stdout or "") + ("\n" if proc.stdout and proc.stderr else "") + (proc.stderr or "")
        (case_out / "review-run.log").write_text(log_text, encoding="utf-8")

        c1 = read_review_status(case_out / "review-c1.json")
        c2 = read_review_status(case_out / "review-c2.json")

        if proc.returncode == 0:
            status = "dry_run_ok" if args.dry_run else "ok"
            print(
                f"[{idx:>2}/{len(cases)}] [OK]   {case_id:<15} density={density:<6} "
                f"c1_comments={c1['comments']} c2_comments={c2['comments']} ({elapsed}s)"
            )
            err_msg = None
        else:
            failures += 1
            status = "failed"
            tail = "\n".join(log_text.strip().splitlines()[-3:])
            err_msg = f"exit={proc.returncode}: {tail}"
            print(f"[{idx:>2}/{len(cases)}] [FAIL] {case_id:<15} {err_msg}", file=sys.stderr)

        existing_records[case_id] = {
            "case_id": case_id,
            "project": case["project"],
            "caller_density": density,
            "status": status,
            "duration_seconds": elapsed,
            "c1": c1,
            "c2": c2,
            "error": err_msg,
            "updated_at_utc": datetime.now(timezone.utc).isoformat(),
        }

        # Salva progresso incrementalmente a cada caso (retomavel em caso de interrupcao)
        run_manifest = {
            "schema_version": 1,
            "updated_at_utc": datetime.now(timezone.utc).isoformat(),
            "dataset": str(dataset_path.relative_to(PROJECT_ROOT))
            if dataset_path.is_relative_to(PROJECT_ROOT)
            else str(dataset_path),
            "mode": args.mode,
            "depth": args.depth,
            "dry_run": args.dry_run,
            "llm": llm_meta,
            "total_recorded": len(existing_records),
            "cases": [existing_records[k] for k in sorted(existing_records)],
        }
        manifest_path.write_text(json.dumps(run_manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print("")
    print(f"Manifesto da rodada atualizado em: {manifest_path}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
