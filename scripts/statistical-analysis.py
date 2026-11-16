#!/usr/bin/env python3
"""
ImpactReview: Análise Estatística Pareada (C1 vs C2)

Responde a duas perguntas que a média simples não responde:
1. Variância: quão dispersas são as notas por condição e quão instável é o
   revisor quando o mesmo caso é executado mais de uma vez (rodadas repetidas).
2. Significância: a diferença C2 - C1 é distinguível de zero?

Desenho: cada PR é avaliado nas duas condições, logo as amostras são PAREADAS.
Testes aplicados por dimensão e no total:
- Teste t de Student pareado (scipy.stats.ttest_rel), H1 bilateral e unilateral (C2 > C1);
- Wilcoxon signed-rank (não paramétrico), recomendado porque as notas são
  ordinais (0-2) e n é pequeno; Shapiro-Wilk sobre os deltas indica se a
  premissa de normalidade do teste t é plausível;
- Tamanho de efeito d_z de Cohen (média dos deltas / desvio-padrão dos deltas);
- IC 95% da média dos deltas (distribuição t) e IC bootstrap percentil;
- Correção de Holm para as 5 dimensões (comparações múltiplas).

Com várias rodadas (--runs dir1 dir2 ...), as notas de cada caso são primeiro
promediadas entre rodadas (evita pseudo-replicação: a unidade experimental é o
PR, não a execução) e a variância intra-caso entre rodadas é reportada à parte.

Entradas aceitas por rodada: diretório com PR-XX/judge-c1.json e judge-c2.json,
ou um evaluation-summary.csv gerado por evaluate-reviews.py.

Uso:
  python scripts/statistical-analysis.py
  python scripts/statistical-analysis.py --runs output/runs/run-1 output/runs/run-2 output/runs/run-3
  python scripts/statistical-analysis.py --runs output/benchmark/evaluation-summary.csv --out output/stats
"""

import argparse
import csv
import json
import math
import sys
from pathlib import Path
from typing import Dict, List, Optional

try:
    import numpy as np
    from scipy import stats
except ImportError:
    print("[ERRO] Requer numpy e scipy: pip install numpy scipy")
    sys.exit(1)

DIMENSIONS = [
    ("injected_fault_detection", "Detecção da Falha", "fault_detection"),
    ("interprocedural_impact_awareness", "Consciência Interprocedural", "interprocedural"),
    ("causal_explanation", "Explicação Causal", "causal"),
    ("actionability", "Acionabilidade", "actionability"),
    ("hallucination_and_grounding", "Grounding / Não-Alucinação", "grounding"),
]
TOTAL = ("total", "TOTAL (0-10)", "total")
PRIMARY = "interprocedural_impact_awareness"
METRICS = DIMENSIONS + [TOTAL]
ALPHA = 0.05


def _read_json(path: Path) -> Optional[dict]:
    if not path.is_file():
        return None
    with open(path, "r", encoding="utf-8-sig") as f:
        data = json.load(f)
    if isinstance(data, list) and data:
        data = data[0]
    return data


def _scores_from_judge(judge: dict) -> Dict[str, float]:
    scores = judge.get("scores", {})
    out = {key: float(scores.get(key, {}).get("score", 0)) for key, _, _ in DIMENSIONS}
    out["total"] = float(judge.get("total_score", sum(out.values())))
    return out


def load_run(source: Path) -> Dict[str, Dict[str, Dict[str, float]]]:
    """Retorna {case_id: {"C1": {metric: score}, "C2": {...}}}."""
    run: Dict[str, Dict[str, Dict[str, float]]] = {}
    if source.is_file() and source.suffix.lower() == ".csv":
        with open(source, "r", encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                c1, c2 = {}, {}
                for key, _, short in DIMENSIONS:
                    if f"c1_{short}" in row and row[f"c1_{short}"] != "":
                        c1[key] = float(row[f"c1_{short}"])
                        c2[key] = float(row[f"c2_{short}"])
                c1["total"] = float(row["c1_total"])
                c2["total"] = float(row["c2_total"])
                run[row["id"]] = {"C1": c1, "C2": c2}
        return run

    if source.is_dir():
        for case_dir in sorted(p for p in source.iterdir() if p.is_dir() and p.name.startswith("PR-")):
            j1 = _read_json(case_dir / "judge-c1.json")
            j2 = _read_json(case_dir / "judge-c2.json")
            if j1 and j2:
                run[case_dir.name] = {"C1": _scores_from_judge(j1), "C2": _scores_from_judge(j2)}
        if not run and (source / "evaluation-summary.csv").is_file():
            return load_run(source / "evaluation-summary.csv")
        return run

    raise FileNotFoundError(f"Fonte não encontrada: {source}")


def holm(pvalues: List[Optional[float]]) -> List[Optional[float]]:
    idx = [i for i, p in enumerate(pvalues) if p is not None and not math.isnan(p)]
    order = sorted(idx, key=lambda i: pvalues[i])
    m = len(order)
    adjusted: List[Optional[float]] = [None] * len(pvalues)
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * pvalues[i]))
        adjusted[i] = running
    return adjusted


def bootstrap_ci(deltas: np.ndarray, n_boot: int = 10000, seed: int = 42) -> List[float]:
    rng = np.random.default_rng(seed)
    means = rng.choice(deltas, size=(n_boot, len(deltas)), replace=True).mean(axis=1)
    return [float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))]


def analyze_metric(c1: np.ndarray, c2: np.ndarray) -> dict:
    deltas = c2 - c1
    n = len(deltas)
    res = {
        "n": n,
        "c1_mean": float(c1.mean()), "c1_sd": float(c1.std(ddof=1)) if n > 1 else 0.0,
        "c1_var": float(c1.var(ddof=1)) if n > 1 else 0.0,
        "c2_mean": float(c2.mean()), "c2_sd": float(c2.std(ddof=1)) if n > 1 else 0.0,
        "c2_var": float(c2.var(ddof=1)) if n > 1 else 0.0,
        "delta_mean": float(deltas.mean()),
        "delta_sd": float(deltas.std(ddof=1)) if n > 1 else 0.0,
        "c2_better": int((deltas > 0).sum()), "ties": int((deltas == 0).sum()), "c1_better": int((deltas < 0).sum()),
        "t": None, "p_t_two_sided": None, "p_t_one_sided": None, "ci95_t": None, "ci95_bootstrap": None,
        "cohen_dz": None, "wilcoxon_W": None, "p_wilcoxon_two_sided": None, "p_wilcoxon_one_sided": None,
        "shapiro_p": None, "note": "",
    }
    if n < 2:
        res["note"] = "n < 2"
        return res
    if res["delta_sd"] == 0:
        res["note"] = "deltas constantes (variância zero): teste indefinido"
        return res

    t = stats.ttest_rel(c2, c1)
    res["t"] = float(t.statistic)
    res["p_t_two_sided"] = float(t.pvalue)
    res["p_t_one_sided"] = float(stats.ttest_rel(c2, c1, alternative="greater").pvalue)
    se = res["delta_sd"] / math.sqrt(n)
    tcrit = float(stats.t.ppf(0.975, n - 1))
    res["ci95_t"] = [res["delta_mean"] - tcrit * se, res["delta_mean"] + tcrit * se]
    res["ci95_bootstrap"] = bootstrap_ci(deltas)
    res["cohen_dz"] = res["delta_mean"] / res["delta_sd"]

    nonzero = deltas[deltas != 0]
    if len(nonzero) >= 1:
        # zsplit mantém os empates no ranking (Pratt/zsplit é o mais conservador com muitos zeros)
        w2 = stats.wilcoxon(c2, c1, zero_method="zsplit", alternative="two-sided")
        w1 = stats.wilcoxon(c2, c1, zero_method="zsplit", alternative="greater")
        res["wilcoxon_W"] = float(w2.statistic)
        res["p_wilcoxon_two_sided"] = float(w2.pvalue)
        res["p_wilcoxon_one_sided"] = float(w1.pvalue)
    if n >= 3:
        res["shapiro_p"] = float(stats.shapiro(deltas).pvalue)
    return res


def run_variability(runs: List[Dict[str, Dict[str, Dict[str, float]]]], cases: List[str]) -> dict:
    """Desvio-padrão intra-caso entre rodadas (instabilidade do revisor+juiz)."""
    out = {}
    for key, _, _ in METRICS:
        if not all(key in r[c]["C1"] for r in runs for c in cases):
            continue
        per_cond = {}
        for cond in ("C1", "C2"):
            sds, flips = [], 0
            for cid in cases:
                vals = [r[cid][cond][key] for r in runs if cid in r and key in r[cid][cond]]
                if len(vals) >= 2:
                    sds.append(float(np.std(vals, ddof=1)))
                    flips += int(len(set(vals)) > 1)
            per_cond[cond] = {
                "mean_within_case_sd": float(np.mean(sds)) if sds else None,
                "cases_with_disagreement": flips,
            }
        # estabilidade do vencedor por caso
        winner_flips = 0
        for cid in cases:
            signs = {int(np.sign(r[cid]["C2"][key] - r[cid]["C1"][key])) for r in runs
                     if cid in r and key in r[cid]["C1"]}
            winner_flips += int(len(signs) > 1)
        per_cond["cases_where_winner_changes"] = winner_flips
        out[key] = per_cond
    return out


def fmt(v, nd=3):
    if v is None:
        return "—"
    if isinstance(v, list):
        return f"[{v[0]:+.2f}, {v[1]:+.2f}]"
    return f"{v:.{nd}f}"


def fmt_p(p):
    if p is None:
        return "—"
    return "< 0.001" if p < 0.001 else f"{p:.3f}"


def build_markdown(results: dict, variability: Optional[dict], n_runs: int, sources: List[str]) -> str:
    md = ["# ImpactReview: Análise Estatística Pareada (C1 vs C2)", ""]
    md.append(f"- **Casos (pares):** {results[TOTAL[0]]['n']}")
    md.append(f"- **Rodadas agregadas:** {n_runs} ({', '.join(sources)})")
    md.append(f"- **Nível de significância:** α = {ALPHA}.")
    md.append("- **Desfecho primário (a priori):** Consciência Interprocedural, sem correção. "
              "Demais dimensões são secundárias, com p corrigido por Holm entre si (coluna p Holm).")
    md.append("- **Unidade experimental:** o PR. Com múltiplas rodadas, as notas são promediadas por caso antes do teste.")
    md.append("")
    md.append("## 1. Estatística Descritiva e Variância")
    md.append("")
    md.append("| Métrica | Média C1 ± DP | Var C1 | Média C2 ± DP | Var C2 | Δ médio ± DP | C2>C1 / = / C1>C2 |")
    md.append("| :--- | :---: | :---: | :---: | :---: | :---: | :---: |")
    for key, name, _ in METRICS:
        r = results.get(key)
        if not r:
            continue
        md.append(f"| **{name}** | {r['c1_mean']:.2f} ± {r['c1_sd']:.2f} | {r['c1_var']:.3f} | "
                  f"{r['c2_mean']:.2f} ± {r['c2_sd']:.2f} | {r['c2_var']:.3f} | "
                  f"{r['delta_mean']:+.2f} ± {r['delta_sd']:.2f} | {r['c2_better']} / {r['ties']} / {r['c1_better']} |")
    md.append("")
    md.append("## 2. Testes de Hipótese Pareados")
    md.append("")
    md.append("H0: média (ou mediana) de Δ = C2 − C1 é zero. H1 bilateral; a coluna unilateral testa C2 > C1.")
    md.append("")
    md.append("| Métrica | t | p (t, bilat.) | p (t, unilat.) | p Holm | IC 95% Δ (t) | IC 95% Δ (bootstrap) | d_z | p Wilcoxon (bilat.) | Shapiro p | Obs. |")
    md.append("| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |")
    for key, name, _ in METRICS:
        r = results.get(key)
        if not r:
            continue
        name = f"{name} (primário)" if key == PRIMARY else name
        md.append(f"| **{name}** | {fmt(r['t'], 2)} | {fmt_p(r['p_t_two_sided'])} | {fmt_p(r['p_t_one_sided'])} | "
                  f"{fmt_p(r.get('p_t_holm'))} | {fmt(r['ci95_t'])} | {fmt(r['ci95_bootstrap'])} | "
                  f"{fmt(r['cohen_dz'], 2)} | {fmt_p(r['p_wilcoxon_two_sided'])} | {fmt_p(r['shapiro_p'])} | {r['note']} |")
    md.append("")
    md.append("Leitura: d_z ≈ 0.2 pequeno, 0.5 médio, 0.8 grande. Shapiro p < 0.05 indica deltas não normais; "
              "nesse caso o Wilcoxon é o teste de referência. Notas ordinais de 0 a 2 com muitos empates tornam o "
              "Wilcoxon mais adequado que o t; ambos são reportados para transparência.")
    md.append("")

    if variability:
        md.append("## 3. Variabilidade entre Rodadas (Estabilidade do Pipeline)")
        md.append("")
        md.append("Cada rodada reexecuta revisor e juiz sobre os mesmos 20 PRs. DP intra-caso alto indica que uma única execução não basta.")
        md.append("")
        md.append("| Métrica | DP intra-caso C1 | Casos instáveis C1 | DP intra-caso C2 | Casos instáveis C2 | Casos em que o vencedor muda |")
        md.append("| :--- | :---: | :---: | :---: | :---: | :---: |")
        for key, name, _ in METRICS:
            v = variability.get(key)
            if not v:
                continue
            md.append(f"| **{name}** | {fmt(v['C1']['mean_within_case_sd'], 2)} | {v['C1']['cases_with_disagreement']} | "
                      f"{fmt(v['C2']['mean_within_case_sd'], 2)} | {v['C2']['cases_with_disagreement']} | "
                      f"{v['cases_where_winner_changes']} |")
        md.append("")
    return "\n".join(md) + "\n"


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Teste t pareado, Wilcoxon e variância C1 vs C2")
    ap.add_argument("--runs", nargs="+", default=["output/benchmark"],
                    help="Diretórios de rodada (com PR-XX/judge-c*.json) ou CSVs evaluation-summary.csv")
    ap.add_argument("--out", default="output/benchmark", help="Diretório de saída do relatório")
    args = ap.parse_args()

    root = Path(__file__).resolve().parent.parent
    runs = []
    for src in args.runs:
        p = Path(src)
        p = p if p.is_absolute() else root / p
        run = load_run(p)
        if not run:
            print(f"[ERRO] Nenhum par judge-c1/judge-c2 encontrado em {p}")
            sys.exit(1)
        runs.append(run)

    cases = sorted(set.intersection(*(set(r) for r in runs)))
    if len(cases) < 2:
        print("[ERRO] Menos de 2 casos em comum entre as rodadas.")
        sys.exit(1)

    results = {}
    for key, _, _ in METRICS:
        if not all(key in r[c]["C1"] for r in runs for c in cases):
            continue
        c1 = np.array([np.mean([r[c]["C1"][key] for r in runs]) for c in cases])
        c2 = np.array([np.mean([r[c]["C2"][key] for r in runs]) for c in cases])
        results[key] = analyze_metric(c1, c2)

    # Desfecho primário declarado a priori: consciência interprocedural (sem correção).
    # As demais dimensões são secundárias/exploratórias e recebem correção de Holm entre si.
    dim_keys = [k for k, _, _ in DIMENSIONS if k in results and k != PRIMARY]
    if PRIMARY in results:
        results[PRIMARY]["p_t_holm"] = results[PRIMARY]["p_t_two_sided"]
        results[PRIMARY]["p_wilcoxon_holm"] = results[PRIMARY]["p_wilcoxon_two_sided"]
    adj = holm([results[k]["p_t_two_sided"] for k in dim_keys])
    adj_w = holm([results[k]["p_wilcoxon_two_sided"] for k in dim_keys])
    for k, a, aw in zip(dim_keys, adj, adj_w):
        results[k]["p_t_holm"] = a
        results[k]["p_wilcoxon_holm"] = aw

    variability = run_variability(runs, cases) if len(runs) > 1 else None

    out_dir = Path(args.out)
    out_dir = out_dir if out_dir.is_absolute() else root / out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    md = build_markdown(results, variability, len(runs), args.runs)
    (out_dir / "statistical-analysis.md").write_text(md, encoding="utf-8")
    with open(out_dir / "statistical-analysis.json", "w", encoding="utf-8") as f:
        json.dump({"cases": cases, "runs": args.runs, "metrics": results, "run_variability": variability},
                  f, indent=2, ensure_ascii=False)

    print(md)
    print(f"[OK] Relatório: {out_dir / 'statistical-analysis.md'}")


if __name__ == "__main__":
    main()
