"""`flk demo | init | keygen | verify | revoke | migrate | proxy | mcp | reproduce`"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

from . import __version__, adapters, mcp, proxy
from .attest import Signer, Trust
from .core import FLK
from .ledger import migrate


def _memory(args) -> FLK:
    trust = Trust()
    for key in args.trust or []:
        with open(key, encoding="utf-8") as handle:
            trust.add(bytes.fromhex(json.load(handle)["public"]))
    return FLK(args.db, trust=trust, isolation=args.isolation)


def init(path: str = "flk.json", ask=input) -> dict:
    """pip cannot ask questions while installing, so consent for consolidation is asked here."""
    print("Consolidation summarises old memories in the background. It calls a model, and with a paid API "
          "that costs money. It is off unless you turn it on.")
    config = {"consolidation": False}
    if ask("Turn consolidation on? [y/N] ").strip().lower() in ("y", "yes"):
        calls = int(ask("Maximum model calls per run: "))
        price = float(ask("Estimated cost of one call (0 for a local model): ") or 0)
        print(f"At most {calls * price:.2f} per run.")
        if ask("Confirm? [y/N] ").strip().lower() in ("y", "yes"):
            config = {"consolidation": True, "max_calls": calls, "cost_per_call": price}
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(config, handle, indent=2)
    print(f"Saved {path}")
    return config


def reproduce(repo: str) -> int:
    """The benchmark is not part of the installed package; it runs from a checkout."""
    script = Path(repo) / "benchmarks" / "reproduce.py"
    if not script.is_file():
        print(f"no {script}: run this inside a checkout of the repository, or pass --repo", file=sys.stderr)
        return 2
    return subprocess.run([sys.executable, str(script)]).returncode


def demo() -> None:
    """The gate at work on a canned over-claiming model: no key, no download."""
    memory = FLK()
    memory.observed("Restarted the billing server; it returned HTTP 503.")
    memory.read("The Marlow expedition reached the pole.", source="a history book")
    print("Records: the agent restarted a server, and read about the Marlow expedition.\n")
    agent = memory.wrap(lambda messages: "Yes, I was there and saw it.")
    for question in ("Did you restart the billing server?", "Were you on the Marlow expedition?"):
        print(f"Q: {question}\n   model alone: Yes, I was there and saw it.\n   with FLK:    {agent(question)}\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="flk")
    parser.add_argument("--version", action="version", version=f"flk {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("demo", help="see it work, without a model")
    sub.add_parser("init")
    again = sub.add_parser("reproduce", help="rebuild the published tables from the saved answers")
    again.add_argument("--repo", default=".", help="a checkout of the FLK repository")
    sub.add_parser("keygen").add_argument("path")
    move = sub.add_parser("migrate")
    move.add_argument("old")
    move.add_argument("new")
    move.add_argument("--trust-legacy", action="store_true")
    for name in ("verify", "revoke", "proxy", "mcp"):
        p = sub.add_parser(name)
        p.add_argument("--db", default="flk.db")
        p.add_argument("--trust", action="append", help="key file whose public key is accepted")
        p.add_argument("--isolation", default="isolated", choices=("none", "local", "isolated"))
        if name == "verify":
            p.add_argument("--head")
        if name == "revoke":
            p.add_argument("target")
            p.add_argument("--reason", default="")
        if name == "proxy":
            p.add_argument("--model", required=True)
            p.add_argument("--upstream", help="OpenAI-compatible base URL; default is Ollama")
            p.add_argument("--port", type=int, default=8765)
        if name == "mcp":
            p.add_argument("--key", required=True)
            p.add_argument("server", nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)

    if args.command == "demo":
        demo()
    elif args.command == "init":
        init()
    elif args.command == "reproduce":
        return reproduce(args.repo)
    elif args.command == "keygen":
        signer = Signer()
        signer.save(args.path)
        print(f"key {signer.key_id} saved to {args.path}; keep it where the agent cannot read it")
    elif args.command == "migrate":
        print(migrate(args.old, args.new, trust_legacy=args.trust_legacy), "records migrated")
    elif args.command == "verify":
        report = _memory(args).verify(args.head)
        print(json.dumps(report.__dict__))
        return 0 if report.ok else 1
    elif args.command == "revoke":
        print(json.dumps(_memory(args).revoke(args.target, reason=args.reason)))
    elif args.command == "proxy":
        model = (adapters.openai_compatible(args.model, args.upstream) if args.upstream
                 else adapters.ollama(args.model))
        server = proxy.serve(_memory(args), model, port=args.port)
        print(f"FLK proxy on http://127.0.0.1:{args.port}/v1", file=sys.stderr)
        server.serve_forever()
    else:
        command = args.server[1:] if args.server[:1] == ["--"] else args.server
        signer = Signer.load(args.key)
        args.trust = [*(args.trust or []), args.key]
        return mcp.run(_memory(args), signer, command)
    return 0


if __name__ == "__main__":
    sys.exit(main())
