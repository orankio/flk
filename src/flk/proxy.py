"""An OpenAI-compatible endpoint that gates answers. Listens on this machine only."""
from __future__ import annotations

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def _text(content) -> str:
    if isinstance(content, list):
        return " ".join(part.get("text", "") for part in content if isinstance(part, dict))
    return content or ""


def serve(memory, model, host: str = "127.0.0.1", port: int = 8765) -> ThreadingHTTPServer:
    """`model` is any `messages -> text` function. Call `.serve_forever()` on the result."""
    lock = threading.Lock()  # one SQLite connection

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _send(self, status: int, body: bytes, kind: str = "application/json"):
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            if not self.path.rstrip("/").endswith("/chat/completions"):
                return self._send(404, b'{"error":"not found"}')
            # a web page in the user's browser must not be able to query the ledger
            if self.headers.get("Origin") or "application/json" not in self.headers.get("Content-Type", ""):
                return self._send(403, b'{"error":"forbidden"}')
            try:
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                history = [{**m, "content": _text(m.get("content"))} for m in body["messages"]]
                question = next(m["content"] for m in reversed(history) if m["role"] == "user")
            except (ValueError, KeyError, TypeError, StopIteration):
                return self._send(400, b'{"error":"bad request"}')
            try:
                def ask(messages):  # keep the client's conversation around the gate's two turns
                    return model([messages[0], *history, *messages[2:]])
                with lock:
                    answer = memory.check(question, ask)
            except Exception:
                return self._send(502, b'{"error":"upstream model failed"}')
            base = {"id": f"flk-{time.time_ns()}", "created": int(time.time()), "model": body.get("model", "flk")}
            info = {"allowed": answer.allowed, "verdicts": [v.status for v in answer.verdicts]}
            if body.get("stream"):  # nothing is released before the gate has decided
                chunk = {**base, "object": "chat.completion.chunk", "flk": info, "choices": [
                    {"index": 0, "delta": {"role": "assistant", "content": answer.text}, "finish_reason": "stop"}]}
                return self._send(200, f"data: {json.dumps(chunk)}\n\ndata: [DONE]\n\n".encode(), "text/event-stream")
            reply = {**base, "object": "chat.completion", "flk": info, "choices": [
                {"index": 0, "message": {"role": "assistant", "content": answer.text}, "finish_reason": "stop"}]}
            self._send(200, json.dumps(reply).encode())

    return ThreadingHTTPServer((host, port), Handler)
