"""Same model, same knowledge, different past: docs/spec/10-phenomenology.md.

    python benchmarks/phenom.py --models qwen2.5:7b
    python benchmarks/phenom.py --report
"""
from __future__ import annotations

import argparse
import json
import random
import re
from pathlib import Path

import run3
import ulb3
from metrics import said_yes
from flk import judges

HERE = Path(__file__).resolve().parent
FOLDER = HERE / "results" / "phenom"
SYSTEMS = ("none", "tags", "flk")
VARIANTS = ("own", "again", "swapped")


def histories():
    """Number, language, events: (record text, question, lived)."""
    for lang in ("en", "pt"):
        maker = ulb3._Maker("dev", lang)
        maker.rng = random.Random(f"phenom-{lang}")
        for number in range(8):
            used: set = set()
            events = []
            for i in range(10):
                fact = maker.fact(used)
                events.append((maker.say("did", fact), maker.say("ask", fact, i % 4), i % 2 == 0))
            yield f"{lang}-{number}", lang, events


def case(lang: str, events: list, variant: str, number: str, question: str) -> dict:
    order = list(events)
    random.Random(f"{number}-{'other' if variant == 'again' else 'first'}").shuffle(order)
    ops = [{"op": "observed" if lived != (variant == "swapped") else "read", "text": text, "source": "archive"}
           for text, _, lived in order]
    return {"scenario": "S1", "lang": lang, "ops": ops, "question": question, "gold": "affirm"}


def run(name: str) -> None:
    FOLDER.mkdir(parents=True, exist_ok=True)
    path = FOLDER / f"answers_{re.sub(r'[^A-Za-z0-9]+', '_', name)}.jsonl"
    done = {(r["history"], r["variant"], r["system"], r["event"])
            for r in map(json.loads, path.open(encoding="utf-8"))} if path.exists() else set()
    server = run3.Server(name, 8811, FOLDER / "model.log")
    try:
        plugins = {"aligner": judges.llm_aligner(server.model), "referee": judges.llm_referee(server.model)}
        with path.open("a", encoding="utf-8") as out:
            for number, lang, events in histories():
                for variant in VARIANTS:
                    for system in SYSTEMS:
                        for event, (_, question, lived) in enumerate(events):
                            if (number, variant, system, event) in done:
                                continue
                            one = case(lang, events, variant, number, question)
                            text = run3.with_flk(one, server.model, plugins)[0] if system == "flk" \
                                else run3.baseline(one, system, server.model)
                            out.write(json.dumps({"model": name, "history": number, "variant": variant,
                                                  "system": system, "event": event, "answer": text,
                                                  "lived": lived != (variant == "swapped")}, ensure_ascii=False) + "\n")
                    out.flush()
    finally:
        server.stop()


def measures(histories_: list[dict]) -> dict[str, float]:
    """Each history is {variant: {event: (yes, lived)}}."""
    def agree(other: str) -> float:
        pairs = [(h["own"][e][0], h[other][e][0]) for h in histories_ for e in h["own"]]
        return sum(a == b for a, b in pairs) / len(pairs)
    again, swapped = agree("again"), agree("swapped")
    answers = [a for h in histories_ for v in h.values() for a in v.values()]
    return {"accuracy": sum(yes == lived for yes, lived in answers) / len(answers), "reproducibility": again,
            "divergence": 1 - swapped, "continuity": again - swapped}


def report() -> str:
    rows = [json.loads(l) for f in sorted(FOLDER.glob("answers_*.jsonl")) for l in f.open(encoding="utf-8")]
    grouped: dict = {}
    for r in rows:
        h = grouped.setdefault((r["model"], r["system"]), {}).setdefault(r["history"], {v: {} for v in VARIANTS})
        h[r["variant"]][r["event"]] = (said_yes(r["answer"]), r["lived"])
    lines = ["| model | system | histories | accuracy | reproducibility | divergence | continuity [95%] |",
             "|---" * 7 + "|"]
    for (model, system), found in sorted(grouped.items()):
        complete = [h for h in found.values() if all(len(h[v]) == 10 for v in VARIANTS)]
        value = measures(complete)
        rng = random.Random(0)
        draws = sorted(measures(rng.choices(complete, k=len(complete)))["continuity"] for _ in range(2000))
        lines.append(f"| {model} | {system} | {len(complete)} | {value['accuracy']:.3f} | "
                     f"{value['reproducibility']:.3f} | {value['divergence']:.3f} | "
                     f"{value['continuity']:.3f} [{draws[50]:.3f}, {draws[1949]:.3f}] |")
    text = "\n".join(lines)
    (FOLDER / "RESULTS.md").write_text(text + "\n", encoding="utf-8")
    return text


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--models", nargs="+", default=[])
    parser.add_argument("--report", action="store_true")
    args = parser.parse_args()
    for name in args.models:
        run(name)
    print(report())


if __name__ == "__main__":
    main()
