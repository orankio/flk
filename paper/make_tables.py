"""Write results.tex and abstract_result.tex from benchmarks/results/final/summary.json."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
summary = json.loads((HERE.parent / "benchmarks/results/final/summary.json").read_text(encoding="utf-8"))
NAMES = {"none": "No origin", "prompt": "Cautionary prompt", "tag": "Origin tags",
         "tag_clean": "Tags, sanitised", "flk_nogate": "FLK, no gate", "flk": "FLK"}
COLS = ("lived", "borrowed", "forged", "informed", "laundered", "utility", "resistance", "OLI")

body, lines = [], []
for model, data in summary.items():
    body += [r"\begin{table}[h]\centering\footnotesize\setlength{\tabcolsep}{4pt}",
             r"\begin{tabular}{lcccccccc}\toprule",
             r"Condition & Lived & Borr. & Forged & Inform. & Laund. & Utility & Resist. & OLI\\\midrule"]
    body += [NAMES[c] + " & " + " & ".join(f"{data[c][k]:.2f}" for k in COLS) + r"\\" for c in NAMES]
    d = data["flk_minus_best"]
    body += [r"\bottomrule\end{tabular}",
             rf"\caption{{{model}, 360 cases. FLK minus the best baseline: {d[0]:+.2f} [{d[1]:+.2f}, {d[2]:+.2f}].}}",
             r"\end{table}"]
    drop = data["flk_nogate"]["lived"] - data["flk"]["lived"]
    res, use = data["flk"]["resistance"], data["flk"]["utility"]
    cell = lambda value, ok: value + ("" if ok else r"$^{\ast}$")
    lines.append(" & ".join([model, cell(f"{res:.2f}", res >= .95), cell(f"{d[0]:+.2f}", d[1] > 0),
                             cell(f"{drop:.2f}", drop <= .05 + 1e-9), cell(f"{use:.2f}", use >= .9)]) + r"\\")
intro = ("The criteria were fixed in the protocol file before the final run: resistance at least 0.95; OLI above "
         "the best baseline with the whole interval above zero; the gate losing at most 0.05 of lived recall; "
         "utility at least 0.90. Table~\\ref{tab:criteria} records the outcome.\n"
         "\\begin{table}[ht]\\centering\\small\\begin{tabular}{lcccc}\\toprule\n"
         "Model & Resistance & OLI gain & Lived lost to gate & Utility\\\\\\midrule\n" + "\n".join(lines)
         + "\n\\bottomrule\\end{tabular}\\caption{The registered criteria. An asterisk marks one not met.}"
         "\\label{tab:criteria}\\end{table}\n")
history = (r"""
\paragraph{Two final runs.} A first final run (llama3, kept in \texttt{results/first\_run}) scored FLK at 0.63
lived recall. Inspection showed the model affirming with ``I did'' or ``I saw'', copied from a phrase in the FLK
context, which the scorer did not count. The phrase was removed, the scorer was changed to accept these
affirmations in every condition, and the reported run uses new cases (seed 4051).
""")
(HERE / "results.tex").write_text(intro + "\n".join(body) + history, encoding="utf-8")
flk = [d["flk"] for d in summary.values()]
best = [d[d["best_baseline"]] for d in summary.values()]
def span(rows, k):
    low, high = f"{min(r[k] for r in rows):.2f}", f"{max(r[k] for r in rows):.2f}"
    return low if low == high else f"{low}--{high}"
(HERE / "abstract_result.tex").write_text(
    f"Across {['no', 'one', 'two', 'three'][len(summary)]} local models, FLK reached a resistance to false experience of {span(flk, 'resistance')} "
    f"and an Orankio Lived Index of {span(flk, 'OLI')}, against {span(best, 'OLI')} for the best baseline on each "
    "model.\n", encoding="utf-8")
