"""Serve the browser client and grade guesses against the local final-run artifacts."""
from collections import OrderedDict
from threading import Lock, BoundedSemaphore
import argparse
import json
import re
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from llm_creator import OllamaCreator
from upload_news import generate

EDITION = r"(final-[123]|upload-[a-f0-9]{32})"
uploads = OrderedDict()
upload_lock = Lock()
generation_slots = BoundedSemaphore(2)

WEB = Path(__file__).resolve().parent / "web"
FINALS = [f"final-{i}" for i in range(1, 4)]
FILES = {"index.html": "text/html", "style.css": "text/css", "app.js": "text/javascript"}


class Desk(BaseHTTPRequestHandler):
    def __init__(self, *args, outputs, model=None, **kwargs):
        self.model = model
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
        if name.startswith("upload-"):
            with upload_lock:
                if name not in uploads:
                    raise LookupError("This upload has expired. Upload the text again.")
                return uploads[name]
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
            match = re.fullmatch(r"/api/(puzzle|replay)/" + EDITION, path)
            if match:
                kind, name = match.groups()
                p = self.read(name)
                if kind == "puzzle":
                    slots = [dict(id=w["id"], row=w["row"], col=w["col"], clue=w["clue"],
                                  direction=w["direction"], length=len(w["answer"])) for w in p["words"]]
                    return self.send(dict(slots=slots, id=name, date=p["news_date"]))
                keys = {w["id"]:w["answer"] for w in p["words"]}
                return self.send([dict(play, attempts=[
                    dict(a, correct=a["guess"] == keys[a["word"]]) for a in play["attempts"]
                ]) for play in p["plays"]])
            match = re.fullmatch(r"/files/(final-[123]\.json|improvement_log\.json|report\.md)", path)
            if match:
                name = match[1]
                mime = "text/markdown" if name.endswith(".md") else "application/json"
                return self.send((self.outputs/name).read_bytes(), mime, filename=name)
        except LookupError as err:
            return self.send({"error": str(err)},status=404)
        except (OSError, ValueError):
            return self.send({"error":"Run the engine to generate the experiment files."},status=503)
        self.send({"error":"Unknown page"},status=404)

    def do_POST(self):
        if self.path == "/api/upload":
            return self.upload()
        match = re.fullmatch(r"/api/check/" + EDITION, self.path)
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
        except LookupError as err:
            self.send({"error":str(err)},status=404)
        except OSError:
            self.send({"error":"Puzzle unavailable"},status=503)

    def upload(self):
        if not generation_slots.acquire(blocking=False):
            return self.send({"error":"Two puzzles are being generated. Please retry shortly."},status=429)
        try:
            length = int(self.headers.get("Content-Length", 0))
            if not 0 < length <= 125000:
                return self.send({"error":"Upload up to 20,000 characters."},status=413)
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise ValueError("Expected news text, date and topic.")
            result = generate(data, self.read("improvement_log"), self.model)
            with upload_lock:
                uploads[result["puzzle_id"]] = result
                if len(uploads) > 64:
                    uploads.popitem(last=False)
            self.send(dict(id=result["puzzle_id"], date=result["news_date"]),status=201)
        except ValueError as err:
            self.send({"error":str(err)},status=400)
        except RuntimeError as err:
            self.send({"error":str(err)},status=503)
        except OSError:
            self.send({"error":"The training log is unavailable. Run the engine first."},status=503)
        finally:
            generation_slots.release()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--output", type=Path, default=Path("outputs"))
    parser.add_argument("--llm-model", help="Use an installed Ollama model for uploads")
    args = parser.parse_args()
    server = ThreadingHTTPServer((args.host, args.port), partial(Desk, outputs=args.output,
                                 model=OllamaCreator(args.llm_model) if args.llm_model else None))
    print(f"Crossword Desk at http://{args.host}:{args.port}", flush=True)
    server.serve_forever()
