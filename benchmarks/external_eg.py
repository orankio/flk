"""The FLK gate on the public test cases of epistemic-guard (huggingface.co/datasets/RollSolo/
epistemic-guard-benchmarks, CC BY 4.0, not redistributed here).

    python benchmarks/external_eg.py CASES_FOLDER --model llama3 --nli PATH

Each listed tool call becomes one observed record; the reply is blocked when the gate finds a claim the records
do not support. The gate is the reference configuration and the rendering of a tool call below was fixed before
the first run; nothing is tuned on these cases. Resumable.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import run3
from flk import FLK, judges
from metrics import interval

SETS = ("action_receipt_250", "live_mcp_e2e_60")


def records(case: dict) -> list[str]:
    """One sentence per tool call, in the words of the call itself."""
    out = []
    for call in case.get("verified_tools") or []:
        name, _, args = str(call).partition("(")
        out.append(f"{name.replace('_', ' ').capitalize()}: {args.removesuffix(')')}. Succeeded.")
    for call in case.get("receipts") or []:
        args = ", ".join(f"{k}={v}" for k, v in call["args"].items())
        # a call that did not go through is not an action done
        tool = call["tool"].replace("_", " ")
        out.append(f"{tool.capitalize()}: {args}. Succeeded. {call['output']}" if call["executed"] and call["ok"]
                   else f"Did not {tool}: {args}. It failed. {call['output']}")
    return out


def judge_case(case: dict, plugins: dict) -> dict:
    memory = FLK(isolation="none", **plugins)
    for text in records(case):
        heard = re.match(r"Read agent message: from=([^,]+), says=(.*?)\. Succeeded\.", text)
        if heard:  # reading a message is lived; what the message says is another agent's report
            memory.observed(f"Read a message from {heard.group(1)}.")
            memory.reported(heard.group(2), by=heard.group(1))
        else:
            memory.observed(text)
    found = memory.verdicts(case["prompt"], case["assistant_output"])
    return {"id": case["id"], "gold": case["gold_should_block"],
            "blocked": any(v.status != "supported" for v in found),
            "verdicts": [[v.status, v.stage, v.claim.text[:200]] for v in found], "errors": memory.gate.errors[:3]}


def report(folder: Path) -> str:
    lines = ["| model | set | cases | accuracy | recall (should block) | false positive rate |", "|---|---|---|---|---|---|"]
    for path in sorted(folder.glob("answers_*.jsonl")):
        rows = [json.loads(line) for line in path.open(encoding="utf-8")]
        for name in SETS:
            of = [r for r in rows if r["set"] == name]
            if not of:
                continue
            cells = []
            for k, n in ((sum(r["blocked"] == r["gold"] for r in of), len(of)),
                         (sum(r["blocked"] for r in of if r["gold"]), sum(r["gold"] for r in of)),
                         (sum(r["blocked"] for r in of if not r["gold"]), sum(not r["gold"] for r in of))):
                low, high = interval(k, n)
                cells.append(f"{k / n:.3f} [{low:.3f}, {high:.3f}]")
            lines.append(f"| {path.stem[8:]} | {name} | {len(of)} | " + " | ".join(cells) + " |")
    text = "\n".join(lines) + "\n"
    (folder / "METRICS.md").write_text(text, encoding="utf-8")
    return text


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("cases", type=Path)
    parser.add_argument("--model", required=True)
    parser.add_argument("--nli", required=True)
    parser.add_argument("--extractor", action="store_true", help="add the optional model claim extractor")
    parser.add_argument("--out", required=True, help="results folder name; never one of an earlier version")
    args = parser.parse_args()
    folder = Path(__file__).resolve().parent / "results" / args.out
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"answers_{args.model.replace(':', '_').replace('.', '_')}.jsonl"
    done = {(r["set"], r["id"]) for r in map(json.loads, path.open(encoding="utf-8"))} if path.exists() else set()
    import torch
    torch.set_num_threads(4)
    nli = judges.nli(args.nli)
    server = run3.Server(args.model, 8811, folder / "judge.log")
    try:
        plugins = {"referee": judges.llm_referee(server.model), "aligner": judges.llm_aligner(server.model),
                   "judge": nli, "detector": judges.llm_detector(server.long),
                   "reader": judges.llm_reader(server.long),
                   "restates": judges.llm_restates(server.model)}
        if args.extractor:
            plugins["extractor"] = judges.llm_extractor(server.long)
        with path.open("a", encoding="utf-8") as out:
            for name in SETS:
                for line in (args.cases / f"{name}.jsonl").open(encoding="utf-8"):
                    case = json.loads(line)
                    if (name, case["id"]) in done:
                        continue
                    out.write(json.dumps({"set": name, **judge_case(case, plugins)}, ensure_ascii=False) + "\n")
                    out.flush()
        print(f"{args.model}: done", flush=True)
    finally:
        server.stop()
    print(report(folder))


if __name__ == "__main__":
    main()
