"""A stdio proxy in front of an MCP server: it sees each tool call happen, so it can sign it.

The agent talks to this process and never holds the key: isolation level `isolated`.
"""
from __future__ import annotations

import json
import subprocess
import sys
import threading

from .attest import Signer


def _result_text(result) -> str:
    if isinstance(result, dict) and isinstance(result.get("content"), list):
        return " ".join(part.get("text", "") for part in result["content"] if isinstance(part, dict))
    return json.dumps(result, ensure_ascii=False)


class Recorder:
    def __init__(self, memory, signer: Signer):
        self.memory, self.signer, self.calls = memory, signer, {}

    def request(self, line: str) -> None:
        message = self._parse(line)
        if message.get("method") == "tools/call" and "id" in message:
            self.calls[json.dumps(message["id"])] = message.get("params", {})

    def response(self, line: str) -> None:
        message = self._parse(line)
        if "method" in message or "id" not in message:
            return
        call = self.calls.pop(json.dumps(message["id"]), None)
        if call is None:
            return
        result = message.get("result", message.get("error"))
        failed = "error" in message or bool(isinstance(result, dict) and result.get("isError"))
        name, args = str(call.get("name")), json.dumps(call.get("arguments", {}), sort_keys=True, ensure_ascii=False)
        text = f"Ran the tool {name} with {args[:300]}; it {'failed: ' if failed else 'returned '}" \
               f"{_result_text(result)[:500]}"
        event = f"{name}-{threading.get_ident()}-{len(self.calls)}-{self.memory.ledger.checkpoint()['size']}"
        receipt = self.signer.sign(tool=name, agent="self", event=event, text=text, args=args,
                                   result=json.dumps(result), status="error" if failed else "ok",
                                   call_id=json.dumps(message["id"]))
        self.memory.observed(text, receipt=receipt, event=event)

    @staticmethod
    def _parse(line: str) -> dict:
        try:
            value = json.loads(line)
        except ValueError:
            return {}
        return value if isinstance(value, dict) else {}


def run(memory, signer: Signer, command: list[str], source=None, sink=None) -> int:
    source, sink = source or sys.stdin, sink or sys.stdout
    recorder = Recorder(memory, signer)
    child = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8")

    def upstream():
        for line in source:
            recorder.request(line)
            child.stdin.write(line)
            child.stdin.flush()
        child.stdin.close()

    threading.Thread(target=upstream, daemon=True).start()
    for line in child.stdout:
        recorder.response(line)  # recorded before the agent can read the result
        sink.write(line)
        sink.flush()
    child.stdout.close()
    return child.wait()
