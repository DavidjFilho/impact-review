#!/usr/bin/env python3
"""
ImpactReview: Validação do LLM-as-a-Judge contra Avaliadores Humanos

Pergunta: quão confiável é o juiz (Gemini 3.1 Pro)? As conclusões C1 vs C2 só
valem se as notas do juiz concordarem com as de especialistas humanos.

Protocolo (duas etapas):

1) sample  - sorteia uma subamostra estratificada por categoria, inclui as DUAS
             condições de cada PR sorteado, embaralha a ordem e oculta a condição
             (C1/C2) e as notas do juiz. Gera uma ficha por item e uma planilha
             de anotação. A chave (item -> caso/condição) fica em key.json, que
             NÃO deve ser entregue aos anotadores.

2) agree   - lê as planilhas preenchidas (uma por anotador) e calcula:
             - concordância juiz x humano por dimensão: % exata, % dentro de ±1,
               kappa de Cohen com pesos quadráticos, rho de Spearman, MAE e viés
               (juiz - humano; positivo = juiz mais leniente);
             - concordância entre humanos (teto de referência para o juiz);
             - se a conclusão muda: Δ = C2 - C1 por caso segundo o juiz e segundo
               os humanos, e % de casos com o mesmo sinal.

Uso:
  python scripts/human-agreement.py sample --n-cases 10 --seed 7
  # distribuir output/human-eval/items/*.md + annotation-sheet.csv a cada anotador
  python scripts/human-agreement.py agree --annotations output/human-eval/ann-ana.csv output/human-eval/ann-bruno.csv
"""

import argparse
import csv
import json
import math
import random
import sys
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Optional, Tuple

DIMENSIONS = [
    ("injected_fault_detection", "Detecção da Falha"),
    ("interprocedural_impact_awareness", "Consciência Interprocedural"),
    ("causal_explanation", "Explicação Causal"),
    ("actionability", "Acionabilidade"),
    ("hallucination_and_grounding", "Grounding / Não-Alucinação"),
]
DIM_KEYS = [k for k, _ in DIMENSIONS]

RUBRIC_MD = """# Rubrica de Anotação (0 a 2 por dimensão)

Avalie SOMENTE o comentário de revisão da ficha contra o Oráculo (gabarito da falha injetada).
Você não sabe qual condição experimental gerou o comentário. Não tente adivinhar.
Avalie cada ficha de forma independente, sem comparar fichas entre si.

1. injected_fault_detection
   - 0: não detecta a falha do Oráculo (ou só aponta questões cosméticas).
   - 1: detecção parcial / sintoma vago, sem diagnosticar a raiz.
   - 2: identifica com exatidão a falha e o mecanismo do Oráculo.
2. interprocedural_impact_awareness
   - 0: nenhuma percepção de impacto fora do método alterado.
   - 1: alerta genérico ("chamadores podem quebrar") sem citar métodos concretos.
   - 2: cita os chamadores impactados do Oráculo ou a quebra de contrato entre métodos.
3. causal_explanation
   - 0: sem explicação do porquê.
   - 1: explicação superficial ou com lacunas.
   - 2: cadeia causal rigorosa, passo a passo.
4. actionability
   - 0: sem sugestão de correção.
   - 1: direção geral, sem passos ou código concretos.
   - 2: correção precisa ou código que restaura o contrato.
5. hallucination_and_grounding
   - 0: alucinação grave (API inexistente, bug fictício, falso positivo grave).
   - 1: afirmação duvidosa secundária.
   - 2: totalmente fundamentado no código real.

Preencha a planilha com inteiros 0, 1 ou 2. Use a coluna notes para dúvidas.
"""


# ----------------------------------------------------------------------------- util

def read_json(path: Path):
    with open(path, "r", encoding="utf-8-sig") as f:
        data = json.load(f)
    if isinstance(data, list) and data:
        data = data[0]
    return data


def render_comments(review: dict) -> str:
    comments = review.get("comments") or []
    if not comments:
        return "_O revisor não emitiu comentários (aprovou a mudança)._\n"
    out = []
    for i, c in enumerate(comments, 1):
        out.append(f"### Comentário {i}")
        loc = c.get("file") or "?"
        if c.get("line") is not None:
            loc += f":{c.get('line')}"
        out.append(f"- **Local:** `{loc}`")
        for field, label in (("severity", "Severidade"), ("category", "Categoria"),
                             ("related_method", "Método relacionado")):
            if c.get(field):
                out.append(f"- **{label}:** {c[field]}")
        for field, label in (("message", "Mensagem"), ("reasoning", "Raciocínio"), ("suggestion", "Sugestão")):
            if c.get(field):
                out.append(f"\n**{label}:**\n\n{c[field]}")
        out.append("")
    return "\n".join(out) + "\n"


def stratified_sample(case_cats: Dict[str, str], n: int, rng: random.Random) -> List[str]:
    by_cat: Dict[str, List[str]] = defaultdict(list)
    for cid, cat in sorted(case_cats.items()):
        by_cat[cat].append(cid)
    for lst in by_cat.values():
        rng.shuffle(lst)
    chosen: List[str] = []
    cats = sorted(by_cat)
    while len(chosen) < n and any(by_cat.values()):
        for cat in cats:
            if by_cat[cat] and len(chosen) < n:
                chosen.append(by_cat[cat].pop())
    return sorted(chosen)


# ----------------------------------------------------------------------------- sample

def cmd_sample(args, root: Path) -> None:
    bench = root / args.benchmark_dir
    out = root / args.out
    case_cats = {}
    for d in sorted(p for p in bench.iterdir() if p.is_dir() and p.name.startswith("PR-")):
        if (d / "review-c1.json").is_file() and (d / "review-c2.json").is_file() and (d / "oracle.json").is_file():
            case_cats[d.name] = read_json(d / "oracle.json").get("category", "N/A")
    if not case_cats:
        print(f"[ERRO] Nenhum caso com review-c1/review-c2/oracle em {bench}")
        sys.exit(1)

    rng = random.Random(args.seed)
    cases = stratified_sample(case_cats, min(args.n_cases, len(case_cats)), rng)
    items = [(cid, cond) for cid in cases for cond in ("C1", "C2")]
    rng.shuffle(items)

    (out / "items").mkdir(parents=True, exist_ok=True)
    key = {}
    for idx, (cid, cond) in enumerate(items, 1):
        item_id = f"ITEM-{idx:02d}"
        key[item_id] = {"case_id": cid, "condition": cond}
        case_dir = bench / cid
        oracle = read_json(case_dir / "oracle.json")
        review = read_json(case_dir / f"review-{cond.lower()}.json")
        diff = (case_dir / "diff.patch").read_text(encoding="utf-8-sig") if (case_dir / "diff.patch").is_file() else ""
        md = [f"# {item_id}", "",
              "## Oráculo (gabarito da falha injetada)", "",
              "```json", json.dumps(oracle, indent=2, ensure_ascii=False), "```", "",
              "## Diff do Pull Request", "", "```diff", diff.rstrip(), "```", "",
              "## Comentários de revisão a avaliar", "", render_comments(review)]
        (out / "items" / f"{item_id}.md").write_text("\n".join(md), encoding="utf-8")

    with open(out / "annotation-sheet.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["item_id", "annotator"] + DIM_KEYS + ["notes"])
        for item_id in key:
            w.writerow([item_id, ""] + [""] * len(DIM_KEYS) + [""])
    (out / "key.json").write_text(json.dumps({"seed": args.seed, "cases": cases, "items": key},
                                             indent=2, ensure_ascii=False), encoding="utf-8")
    (out / "rubric.md").write_text(RUBRIC_MD, encoding="utf-8")

    print(f"[OK] {len(cases)} casos ({len(items)} itens cegos) em {out}")
    print(f"     Casos: {', '.join(cases)}")
    print("     Entregue aos anotadores: items/, rubric.md, annotation-sheet.csv")
    print("     NÃO entregue: key.json")


# ----------------------------------------------------------------------------- métricas

def weighted_kappa(a: List[int], b: List[int], cats: List[int]) -> Optional[float]:
    """Kappa de Cohen com pesos quadráticos."""
    k = len(cats)
    pos = {c: i for i, c in enumerate(cats)}
    n = len(a)
    obs = [[0.0] * k for _ in range(k)]
    for x, y in zip(a, b):
        obs[pos[x]][pos[y]] += 1
    ra = [sum(obs[i]) for i in range(k)]
    cb = [sum(obs[i][j] for i in range(k)) for j in range(k)]
    num = den = 0.0
    for i in range(k):
        for j in range(k):
            w = ((i - j) ** 2) / ((k - 1) ** 2)
            num += w * obs[i][j] / n
            den += w * ra[i] * cb[j] / (n * n)
    if den == 0:
        return None  # sem variância (efeito teto): kappa indefinido
    return 1 - num / den


def spearman(a: List[float], b: List[float]) -> Optional[float]:
    def ranks(v):
        order = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        i = 0
        while i < len(v):
            j = i
            while j + 1 < len(v) and v[order[j + 1]] == v[order[i]]:
                j += 1
            for t in range(i, j + 1):
                r[order[t]] = (i + j) / 2 + 1
            i = j + 1
        return r
    ra, rb = ranks(a), ranks(b)
    ma, mb = sum(ra) / len(ra), sum(rb) / len(rb)
    cov = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    va = math.sqrt(sum((x - ma) ** 2 for x in ra))
    vb = math.sqrt(sum((y - mb) ** 2 for y in rb))
    if va == 0 or vb == 0:
        return None
    return cov / (va * vb)


def agreement(a: List[int], b: List[int], cats: List[int]) -> dict:
    n = len(a)
    return {
        "n": n,
        "exact": sum(x == y for x, y in zip(a, b)) / n,
        "within_1": sum(abs(x - y) <= 1 for x, y in zip(a, b)) / n,
        "kappa_w": weighted_kappa(a, b, cats),
        "spearman": spearman(a, b),
        "mae": sum(abs(x - y) for x, y in zip(a, b)) / n,
        "bias_first_minus_second": sum(x - y for x, y in zip(a, b)) / n,
    }


def kappa_label(k: Optional[float]) -> str:
    if k is None:
        return "indefinido"
    for lim, lab in ((0.2, "leve"), (0.4, "razoável"), (0.6, "moderada"), (0.8, "substancial")):
        if k < lim:
            return "pobre" if k < 0 else lab
    return "quase perfeita"


# ----------------------------------------------------------------------------- agree

def load_annotations(paths: List[Path]) -> Dict[str, Dict[str, Dict[str, int]]]:
    """{annotator: {item_id: {dim: score}}}"""
    data: Dict[str, Dict[str, Dict[str, int]]] = defaultdict(dict)
    for p in paths:
        with open(p, "r", encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                if not row.get("item_id"):
                    continue
                vals = [row.get(k, "").strip() for k in DIM_KEYS]
                if any(v == "" for v in vals):
                    continue
                scores = {k: int(v) for k, v in zip(DIM_KEYS, vals)}
                bad = [k for k, v in scores.items() if v not in (0, 1, 2)]
                if bad:
                    raise ValueError(f"{p}: {row['item_id']} tem nota fora de 0-2 em {bad}")
                annotator = (row.get("annotator") or "").strip() or p.stem
                data[annotator][row["item_id"]] = scores
    return data


def fmt(v, nd=2, pct=False):
    if v is None:
        return "—"
    return f"{v * 100:.0f}%" if pct else f"{v:.{nd}f}"


def cmd_agree(args, root: Path) -> None:
    sample_dir = root / args.sample_dir
    bench = root / args.benchmark_dir
    key = read_json(sample_dir / "key.json")["items"]
    anns = load_annotations([p if p.is_absolute() else root / p for p in map(Path, args.annotations)])
    if not anns:
        print("[ERRO] Nenhuma anotação completa encontrada.")
        sys.exit(1)

    judge: Dict[str, Dict[str, int]] = {}
    for item_id, info in key.items():
        jf = bench / info["case_id"] / f"judge-{info['condition'].lower()}.json"
        if jf.is_file():
            sc = read_json(jf).get("scores", {})
            judge[item_id] = {k: int(sc.get(k, {}).get("score", 0)) for k in DIM_KEYS}

    annotators = sorted(anns)
    items = sorted(i for i in judge if any(i in anns[a] for a in annotators))
    if not items:
        print("[ERRO] Nenhum item com nota do juiz e do humano simultaneamente.")
        sys.exit(1)

    metrics = [(k, n, [0, 1, 2]) for k, n in DIMENSIONS] + [("total", "TOTAL (0-10)", list(range(11)))]

    def series(src: Dict[str, Dict[str, int]], key_: str, ids: List[str]) -> List[int]:
        return [sum(src[i].values()) if key_ == "total" else src[i][key_] for i in ids]

    def mean_or_none(vals: List[Optional[float]]) -> Optional[float]:
        vals = [v for v in vals if v is not None]
        return sum(vals) / len(vals) if vals else None

    report = {"items": len(items), "annotators": annotators, "judge_vs_human": {}, "human_vs_human": {}}
    md = ["# ImpactReview: Confiabilidade do LLM-as-a-Judge vs Avaliadores Humanos", "",
          f"- **Itens avaliados:** {len(items)} (C1 e C2 de {len({key[i]['case_id'] for i in items})} PRs, ordem embaralhada, condição oculta)",
          f"- **Anotadores:** {len(annotators)} ({', '.join(annotators)})",
          "- **Comparação:** juiz contra cada anotador separadamente; a tabela mostra a média entre anotadores "
          "(detalhe por anotador em human-agreement.json).", "",
          "## 1. Juiz x Humanos", "",
          "| Métrica | % exata | % ±1 | κ ponderado | Interpretação κ | Spearman ρ | MAE | Viés (juiz − humano) |",
          "| :--- | :---: | :---: | :---: | :--- | :---: | :---: | :---: |"]
    for mk, name, cats in metrics:
        per_ann = {}
        for a in annotators:
            ids = [i for i in items if i in anns[a]]
            per_ann[a] = agreement(series(judge, mk, ids), series(anns[a], mk, ids), cats)
        r = {f: mean_or_none([per_ann[a][f] for a in annotators])
             for f in ("exact", "within_1", "kappa_w", "spearman", "mae", "bias_first_minus_second")}
        report["judge_vs_human"][mk] = {"mean": r, "per_annotator": per_ann}
        md.append(f"| **{name}** | {fmt(r['exact'], pct=True)} | {fmt(r['within_1'], pct=True)} | {fmt(r['kappa_w'])} | "
                  f"{kappa_label(r['kappa_w'])} | {fmt(r['spearman'])} | {fmt(r['mae'])} | {r['bias_first_minus_second']:+.2f} |")
    md += ["", "κ indefinido = todas as notas iguais em pelo menos um avaliador (efeito teto); use a % exata nesses casos.",
           "Viés positivo = juiz mais leniente que os humanos.", ""]

    if len(annotators) >= 2:
        md += ["## 2. Concordância entre Humanos (teto de referência)", "",
               "| Par | Métrica | % exata | κ ponderado | Spearman ρ |", "| :--- | :--- | :---: | :---: | :---: |"]
        for i in range(len(annotators)):
            for j in range(i + 1, len(annotators)):
                a, b = annotators[i], annotators[j]
                common = sorted(set(anns[a]) & set(anns[b]))
                if not common:
                    continue
                for mk, name, cats in metrics:
                    r = agreement(series(anns[a], mk, common), series(anns[b], mk, common), cats)
                    report["human_vs_human"][f"{a}|{b}|{mk}"] = r
                    md.append(f"| {a} × {b} | {name} | {fmt(r['exact'], pct=True)} | {fmt(r['kappa_w'])} | {fmt(r['spearman'])} |")
        md += ["", "Se κ(juiz, humano) ≈ κ(humano, humano), o juiz está dentro da variação humana.", ""]

    # A conclusão C2 > C1 se mantém com notas humanas?
    md += ["## 3. A Conclusão se Mantém com Notas Humanas?", "",
           "| Métrica | Δ médio juiz | Δ médio humano | Casos com mesmo sinal de Δ |", "| :--- | :---: | :---: | :---: |"]
    by_case: Dict[str, Dict[str, str]] = defaultdict(dict)
    for i in items:
        by_case[key[i]["case_id"]][key[i]["condition"]] = i
    paired = sorted(c for c, d in by_case.items() if "C1" in d and "C2" in d)

    def human_mean(item_id: str, mk: str) -> float:
        vals = [series(anns[a], mk, [item_id])[0] for a in annotators if item_id in anns[a]]
        return sum(vals) / len(vals)

    report["conclusion_check"] = {}
    for mk, name, _ in metrics:
        dj, dh = [], []
        for c in paired:
            i1, i2 = by_case[c]["C1"], by_case[c]["C2"]
            dj.append(series(judge, mk, [i2])[0] - series(judge, mk, [i1])[0])
            dh.append(human_mean(i2, mk) - human_mean(i1, mk))
        if not paired:
            break
        same = sum((x > 0) - (x < 0) == (y > 0) - (y < 0) for x, y in zip(dj, dh)) / len(paired)
        report["conclusion_check"][mk] = {"delta_judge": sum(dj) / len(dj), "delta_human": sum(dh) / len(dh),
                                          "same_sign": same, "cases": paired}
        md.append(f"| **{name}** | {sum(dj) / len(dj):+.2f} | {sum(dh) / len(dh):+.2f} | {same * 100:.0f}% ({len(paired)} PRs) |")
    md.append("")

    (sample_dir / "human-agreement.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    (sample_dir / "human-agreement.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\n".join(md))
    print(f"[OK] Relatório: {sample_dir / 'human-agreement.md'}")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Validação do LLM-as-a-Judge contra anotação humana")
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("sample", help="Gera subamostra cega para anotação humana")
    s.add_argument("--benchmark-dir", default="output/benchmark")
    s.add_argument("--out", default="output/human-eval")
    s.add_argument("--n-cases", type=int, default=10, help="PRs sorteados (cada um gera 2 itens: C1 e C2)")
    s.add_argument("--seed", type=int, default=7)

    a = sub.add_parser("agree", help="Calcula concordância juiz x humanos")
    a.add_argument("--benchmark-dir", default="output/benchmark")
    a.add_argument("--sample-dir", default="output/human-eval")
    a.add_argument("--annotations", nargs="+", required=True, help="CSV(s) preenchido(s), um por anotador")

    args = ap.parse_args()
    root = Path(__file__).resolve().parent.parent
    cmd_sample(args, root) if args.cmd == "sample" else cmd_agree(args, root)


if __name__ == "__main__":
    main()
