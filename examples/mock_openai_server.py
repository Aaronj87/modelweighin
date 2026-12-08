#!/usr/bin/env python3
"""A tiny fake OpenAI-compatible server for local testing.

Run it, then point a ModelWeighIn provider at http://127.0.0.1:11499/v1.

Behavior is driven by the prompt text:
  - prompts containing "READY" get the reply "READY"
  - prompts containing "SLOW" sleep 5 seconds (use a short provider
    timeout to see a timeout result)
  - prompts containing "BADJSON" get a malformed JSON reply
  - anything else gets a short generic reply

It reports a usage block like a real provider. No real model, no network.
Used by the test suite (tests/test_runner_mock.py spins up an equivalent
in-process server) and handy for manual demos.
"""

import json
import time
from http.server import BaseHTTPRequestHandler, HTTPServer


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # keep quiet
        pass

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length) or b"{}")
        prompt = body.get("messages", [{}])[-1].get("content", "")
        if "SLOW" in prompt:
            time.sleep(5)
        if "READY" in prompt:
            text = "READY"
        elif "BADJSON" in prompt:
            text = '{"title": "x", "priority": "high"'
        else:
            text = "Mock response."
        payload = {
            "id": "chatcmpl-mock",
            "object": "chat.completion",
            "model": body.get("model", "mock"),
            "choices": [{"index": 0, "message": {"role": "assistant", "content": text},
                         "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 42, "completion_tokens": 7, "total_tokens": 49},
        }
        raw = json.dumps(payload).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


if __name__ == "__main__":
    print("Mock OpenAI-compatible server at http://127.0.0.1:11499/v1")
    HTTPServer(("127.0.0.1", 11499), Handler).serve_forever()
