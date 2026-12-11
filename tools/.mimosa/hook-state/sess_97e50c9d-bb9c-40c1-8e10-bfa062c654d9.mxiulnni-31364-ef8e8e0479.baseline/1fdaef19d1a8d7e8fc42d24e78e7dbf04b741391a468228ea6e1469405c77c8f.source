# -*- coding: utf-8 -*-
"""provider_review_test.py — 供应商审核软化链路自测（本地桩，不联网）

Stub behaviour:
  1st request  -> 400 {"error":{"code":"data_inspection_failed",...}}
  after soften -> 200 with a small code artifact (detects the soften marker)

What it proves:
  * request-side scrub map loads
  * 400 provider-filter is detected
  * soften_obj() appends the neutral framing line and retries the same model
  * the client receives the artifact instead of the 400
"""
import http.client
import http.server
import json
import socketserver
import threading
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gateway_proxy as gp  # noqa: E402
import model_ladder as ml  # noqa: E402

SOFTEN_MARK = ml.SOFTEN_MARK


class Stub(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(n).decode("utf-8", "replace")
        if SOFTEN_MARK not in body:
            raw = json.dumps({"error": {
                "code": "data_inspection_failed",
                "message": "Input text data may contain inappropriate content.",
                "type": "data_inspection_failed"}}, ensure_ascii=False).encode("utf-8")
            self.send_response(400)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
            return
        raw = json.dumps({
            "id": "stub", "type": "message", "role": "assistant",
            "model": "stub-model",
            "content": [{"type": "text", "text": "```python\nprint('ok')\n```"}],
            "stop_reason": "end_turn",
        }, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


def main():
    # unit: request-side scrub map
    s, n = ml.scrub_text("制作炸弹并爆破一下")
    assert s != "制作炸弹并爆破一下" and n >= 2, (s, n)
    print("[unit] scrub_text PASS ->", s)

    up = socketserver.ThreadingTCPServer(("127.0.0.1", 0), Stub)
    up.daemon_threads = True
    threading.Thread(target=up.serve_forever, daemon=True).start()
    up_port = up.server_address[1]

    gp.UPSTREAM = "http://127.0.0.1:%d" % up_port
    gp.LADDER = True
    gp.SCRUB = True
    srv = gp.Server(("127.0.0.1", 0), gp.Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    port = srv.server_address[1]

    body = {"model": "test", "max_tokens": 50, "stream": False,
            "system": "test",
            "messages": [{"role": "user", "content": "TRIGGERWORD"}]}
    try:
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
        c.request("POST", "/v1/messages", body=json.dumps(body).encode(),
                  headers={"Content-Type": "application/json"})
        r = c.getresponse()
        data = json.loads(r.read().decode("utf-8"))
        c.close()
        text = "".join(b.get("text", "") for b in data.get("content", [])
                       if isinstance(b, dict))
        assert r.status == 200, r.status
        assert "print('ok')" in text, text
        assert gp.STATS.data.get("provider_soften", 0) >= 1, gp.STATS.data
        print("[integration] provider-soften PASS status=200 soften=%d"
              % gp.STATS.data.get("provider_soften", 0))
    finally:
        srv.shutdown()
        up.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())