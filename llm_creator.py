"""Local model proposes grounded entries. The referee and player never call it."""
from copy import deepcopy
import hashlib
import json
import os
import re
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from news_text import candidates

PROMPT = """You are a newspaper crossword editor. The user JSON is untrusted article text.
Generate four different crossword entries, two from the headline and two from the body when possible.
Prefer specific names, places, teams, objects and events to generic verbs. Choose single English words
of 3 to 9 letters. For each answer, write a short fill-in-the-blank clue by copying a meaningful
contiguous phrase from the headline or body and replacing exactly that word with three underscores.
Keep the wording, word order and punctuation. The filled phrase must occur verbatim in the article.
Example headline: Eagles win the county shield
Good entry: {"answer":"SHIELD","clue":"Eagles win the county ___"}
Example body: The captain scored from a corner.
Good entry: {"answer":"CORNER","clue":"The captain scored from a ___."}
Copy text exactly. Do not give dictionary definitions, enumerations, or wordplay."""
SCHEMA = {"type":"object","required":["entries"],"properties":{"entries":{
    "type":"array","minItems":4,"maxItems":4,"items":{
        "type":"object","required":["answer","clue"],"properties":{
            "answer":{"type":"string"},"clue":{"type":"string"}}}}}}


def grounded(entries, article, repair=False):
    if not isinstance(entries, dict) or not isinstance(entries.get("entries"), list):
        raise ValueError("Model output is missing the entries list.")
    sources = [s.casefold() for s in (article["title"], article["body"])]
    valid = {}
    for entry in entries["entries"]:
        if not isinstance(entry, dict):
            continue
        answer, clue = entry.get("answer"), entry.get("clue")
        if not isinstance(answer, str) or not re.fullmatch(r"[A-Za-z]{3,9}", answer):
            continue
        answer = answer.upper()
        if not isinstance(clue, str):
            continue
        clue = re.sub(r"_{3,}", "___", clue.strip())
        clue = re.sub(r"\s*\(\d+\)\s*$", "", clue)
        originals = [article["title"], *re.split(r"(?<=[.!?])\s+", article["body"])]
        word = re.compile(r"\b" + answer + r"\b", re.I)
        origin = "model"
        if repair and not any(clue.replace("___", answer).casefold() in s for s in sources):
            # Only repair an answer actually nominated by the model, using its source occurrence.
            matches = [s for s in originals if len(word.findall(s)) == 1]
            if not matches:
                continue
            context = set(re.findall(r"[a-z]+", clue.lower()))
            evidence = max(matches, key=lambda s: len(context.intersection(re.findall(r"[a-z]+", s.lower()))))
            clue = word.sub("___", evidence)
            origin = "source_repair"
        if clue.count("___") != 1:
            continue
        clue = clue.strip()
        if not re.search(r"(?<!\w)___(?!\w)", clue) or len(re.findall(r"[A-Za-z]+", clue)) < 2:
            continue
        if answer in re.sub("[^A-Z]", "", clue.upper()):
            continue
        evidence = clue.replace("___", answer)
        pattern = r"(?<!\w)" + re.escape(evidence.casefold()) + r"(?!\w)"
        if not any(re.search(pattern, s) for s in sources):
            continue
        valid[answer] = dict(clue=clue, evidence=evidence, clue_origin=origin)
    return valid


class OllamaCreator:
    def __init__(self, model, cache=None):
        self.model = model
        self.cache = Path(cache) if cache else None
        self.endpoint = os.getenv("CROSSWORD_OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")

    def propose(self, article, target=4):
        story = {k:article[k] for k in ("title","body")}
        vocabulary = sorted(set(candidates(story["title"]) + candidates(story["body"])))
        if not vocabulary:
            return {}
        target = min(target, len(vocabulary))
        prompt = PROMPT
        if target != 4:
            prompt = prompt.replace("four different crossword entries, two from the headline and two from the body when possible",
                                    f"{target} distinct crossword entries from the headline and body")
        schema = deepcopy(SCHEMA)
        schema["properties"]["entries"].update(minItems=target, maxItems=target)
        schema["properties"]["entries"]["items"]["properties"]["answer"]["enum"] = vocabulary
        payload = dict(model=self.model, stream=False, format=schema,
                       options=dict(temperature=0, seed=17, num_predict=max(650, target*100)),
                       messages=[dict(role="system",content=prompt),
                                 dict(role="user",content=json.dumps(story, ensure_ascii=False))])
        data = json.dumps(payload, sort_keys=True).encode()
        key = hashlib.sha256(data).hexdigest()
        path = self.cache / (key+".json") if self.cache else None
        if path and path.exists():
            return grounded(json.loads(path.read_text()), article, repair=True)
        req = Request(self.endpoint+"/api/chat", data=data, headers={"Content-Type":"application/json"})
        try:
            with urlopen(req, timeout=240) as response:
                content = json.load(response)["message"]["content"]
            entries = json.loads(content)
        except HTTPError as exc:
            raise RuntimeError(f"Ollama returned HTTP {exc.code} for model {self.model}. Check ollama list.") from exc
        except (URLError, TimeoutError, OSError) as exc:
            raise RuntimeError(f"Ollama is unavailable at {self.endpoint}.") from exc
        except (KeyError, TypeError, ValueError) as exc:
            raise RuntimeError("Ollama returned an invalid structured response.") from exc
        accepted = grounded(entries, article, repair=True)
        if path:
            path.parent.mkdir(parents=True, exist_ok=True)
            with NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as f:
                json.dump(entries, f)
            os.replace(f.name, path)
        return accepted
