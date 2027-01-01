"""Serve the browser client and grade guesses against the local final-run artifacts."""
import argparse
import json
import re
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

WEB = Path(__file__).resolve().parent / "web"
FINALS = [f"final-{i}" for i in range(1, 4)]
FILES = {"index.html": "text/html", "style.css": "text/css", "app.js": "text/javascript"}


class Desk(BaseHTTPRequestHandler):
    def __init__(self, *args, outputs, **kwargs):
        self.outputs = outputs
        super().__init__(*args, **kwargs)

    def send(self, value, mime="application/json", status=200, filename=None):
        data = value if isinstance(value, bytes) else json.dumps(value).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()
        self.wfile.write(data)

    def read(self, name):
        return json.loads((self.outputs / (name + ".json")).read_text(encoding="utf8"))

    def do_GET(self):
        path = urlsplit(self.path).path
        asset = path[1:] or "index.html"
        if asset in FILES:
            return self.send((WEB/asset).read_bytes(), FILES[asset])
        try:
            if path == "/api/editions":
                result = self.read("evaluation")
                return self.send(dict(mode=result["input_mode"], editions=[
                    dict(id=k, date=self.read(k)["news_date"]) for k in FINALS]))
            if path == "/api/learning":
                rounds = [{k:v for k,v in r.items() if k not in ("words","plays")}
                          for r in self.read("improvement_log")]
                return self.send(dict(rounds=rounds, evaluation=self.read("evaluation")))
            match = re.fullmatch(r"/api/(puzzle|replay)/(final-[123])", path)
            if match:
                kind, name = match.groups()
                p = self.read(name)
                if kind == "puzzle":
                    slots = [dict(id=w["id"], row=w["row"], col=w["col"], clue=w["clue"],
                                  direction=w["direction"], length=len(w["answer"])) for w in p["words"]]
                    return self.send(dict(slots=slots, id=name, date=p["news_date"]))
                keys = {w["id"]:w["answer"] for w in p["words"]}
                for play in p["plays"]:
                    for a in play["attempts"]:
                        a["correct"] = a["guess"] == keys[a["word"]]
                return self.send(p["plays"])
            match = re.fullmatch(r"/files/(final-[123]\.json|improvement_log\.json|report\.md)", path)
            if match:
                name = match[1]
                mime = "text/markdown" if name.endswith(".md") else "application/json"
                return self.send((self.outputs/name).read_bytes(), mime, filename=name)
        except (OSError, ValueError, KeyError):
            return self.send({"error":"Run the engine to generate the experiment files."},status=503)
        self.send({"error":"Unknown page"},status=404)

    def do_POST(self):
        match = re.fullmatch(r"/api/check/(final-[123])", self.path)
        if not match:
            return self.send({"error":"Unknown puzzle"},status=404)
        try:
            length = int(self.headers.get("Content-Length", 0))
            if not 0 < length <= 512:
                return self.send({"error":"Invalid request size"},status=400)
            request = json.loads(self.rfile.read(length))
            if not isinstance(request, dict) or not isinstance(request.get("guess"), str):
                raise ValueError()
            words = self.read(match[1])["words"]
            word = next(w for w in words if w["id"] == request.get("word"))
            self.send(dict(correct=request["guess"].strip().upper() == word["answer"]))
        except (StopIteration, ValueError, TypeError):
            self.send({"error":"Invalid entry or guess"},status=400)
        except OSError:
            self.send({"error":"Puzzle unavailable"},status=503)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--output", type=Path, default=Path("outputs"))
    args = parser.parse_args()
    server = ThreadingHTTPServer((args.host, args.port), partial(Desk, outputs=args.output))
    print(f"Crossword Desk at http://{args.host}:{args.port}", flush=True)
    server.serve_forever()
