"""Rebuild the stage-6 tables from the saved raw answers. No model, no GPU, no key.

    python benchmarks/reproduce.py            # check that REPORT.md matches the answers
    python benchmarks/reproduce.py --write    # rewrite REPORT.md
    python benchmarks/reproduce.py --freeze   # authors only: pack the local result folders
"""
from __future__ import annotations

import gzip
import io
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "src"), str(HERE)]

from metrics import table  # noqa: E402

STORE = HERE / "results" / "stage6"
SETS = {   # name -> (local folder, what it is)
    "validation": ("dev-val3", "FLK, validation split (400 cases), reference configuration"),
    "baselines": ("dev-val-base", "other systems, validation split"),
    "ablations": ("dev-val-abl", "parts left out, validation split. Run before the last fixes and with the LLM "
                                 "extractor on, so compare these rows only with each other"),
}


def freeze() -> None:
    STORE.mkdir(parents=True, exist_ok=True)
    for name, (folder, _) in SETS.items():
        lines = [line for f in sorted((HERE / "results" / folder).glob("answers_*.jsonl"))
                 for line in f.open(encoding="utf-8")]
        packed = io.BytesIO()
        with gzip.GzipFile(fileobj=packed, mode="wb", mtime=0) as out:  # no time stamp: same answers, same bytes
            out.write("".join(lines).encode("utf-8"))
        (STORE / f"{name}.jsonl.gz").write_bytes(packed.getvalue())
        print(name, len(lines), "answers")


def build() -> str:
    parts = ["# Stage 6 results, rebuilt from the raw answers", "",
             "The sealed set has not been run. Trajectory experiment: `python benchmarks/phenom.py --report`."]
    for name, (_, what) in SETS.items():
        with gzip.open(STORE / f"{name}.jsonl.gz", "rt", encoding="utf-8") as f:
            rows = [json.loads(line) for line in f]
        parts += ["", f"## {name}", "", f"{what}. {len(rows)} answers.", "", table(rows)]
    return "\n".join(parts) + "\n"


def main(argv: list[str]) -> int:
    if "--freeze" in argv:
        freeze()
        argv = ["--write"]
    text, report = build(), STORE / "REPORT.md"
    if "--write" in argv:
        report.write_text(text, encoding="utf-8", newline="\n")
        print(f"wrote {report}")
        return 0
    same = report.exists() and report.read_text(encoding="utf-8") == text
    print("REPORT.md matches the raw answers" if same else "REPORT.md does NOT match the raw answers")
    return 0 if same else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
