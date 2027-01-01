# News crossword engine

A single batch job trains a crossword creator for five days and freezes it for three unseen editions. The job runs offline with Python 3.11+ or Docker Compose. The bundled experiment uses fictional news. It needs no credentials, model downloads, or third-party Python packages.

## Run with Docker

From this directory:

```sh
docker compose run --build --rm engine --submission-date 2027-01-01
```

The process exits after evaluation and writes to the host's `outputs/` directory. Omit the date to use the container's current date. Compose uses UID/GID 1000 by default. On Linux with a different account ID, prefix the command with `LOCAL_UID=$(id -u) LOCAL_GID=$(id -g)` and ensure the output folder exists and is writable.

For hosting, run the image as a one-shot job with a persistent writable volume mounted at `/app/outputs`. The default image user is 10001. Pass the intended submission date explicitly to control the calendar day across time zones. Each run regenerates its outputs. Use separate output directories for concurrent or archived runs.

## Run locally

```sh
python3 main.py --submission-date 2027-01-01
python3 check_puzzle.py outputs/final-1.json outputs/final-2.json outputs/final-3.json
python3 -m unittest -v
```

## Inspect the experiment

- `outputs/final-{1,2,3}.json` contain grids, numbered entries, source references, and all three attempt histories.
- `outputs/improvement_log.json` records scores, selected entries, attempts, per-group success/failure counts, and learned estimates before and after each round.
- `outputs/evaluation.json` gives the paired baseline and trained scores, input mode, seed, and dates.
- `outputs/report.md` is the one-page write-up generated from the run.

The creator enumerates up to 48 legal layouts per day using seeded, bounded backtracking. Each new entry must cross the existing grid. The selector evaluates the distribution of total solves for each persona and minimizes the sum of expected squared penalties plus the worst expected persona penalty. Equal-cost layouts favor distinct stories. Four shared Beta estimates capture headline visibility and specialty access. Only actual guesses update them. The initial creator uses the same prior for all groups. Training and evaluation run in date order and the evaluator shares the exact same candidate layouts between the frozen policies.

The referee gives the player only blank slots, clues, permitted reading, and letters confirmed from its own correct guesses. The fixed player ranks guesses using lexical overlap, adjacent words, and confirmed letters. It attempts each entry at most once. The referee grades guesses and stops each session at its consecutive-miss limit.

## Supply news

Pass `--news-dir PATH` to read eight UTF-8 files named `YYYY-MM-DD.json`, one per day preceding the submission date. Each is an array of articles. With Docker, add `-v "$PWD/news:/news:ro"` before `engine` and pass `--news-dir /news` after it. The input schema for a fictional article is illustrated below.

```json
[{
  "title": "Harbour relay squad sets a school record",
  "body": "The anchor ran the last leg with a borrowed baton.",
  "topic": "sports",
  "published_date": "2026-12-24",
  "url": "https://example.invalid/2026-12-24/1",
  "candidates": ["RELAY", "BATON"]
}]
```

Supply enough candidate nouns per day for eight interlocking words. The fixture includes 16 per day. Topics are sports, entertainment, current_affairs, and other. Candidate annotations are optional. When absent, the creator ranks words from the headline and body. The extractor checks actual text occurrences and builds sentence-completion clues from them. Replace fixture editions with verified dated articles for a real-news submission. The earliest five files are training editions. The latest three are held out, including the day before submission.

## Browser desk

Run `docker compose up --build -d web`, then open <http://localhost:8080>.
To run locally, use `python3 serve.py` from this directory. The desk reads the completed run in `outputs/`. After regenerating a run, refresh the page. Use `python3 serve.py --output PATH --port 8081` for a separate run.

**Watch agents** replays the recorded attempts for one persona at a time, with pause, step and playback speed. **Play yourself** starts a separate game. Choose a numbered cell or clue, type the entry, and check it. Correct entries fill their crossings. Click a crossing again to switch entries. Human progress is kept for each edition until the page reloads. **Learning log** shows five training updates, the held-out baseline comparison and downloadable assignment artifacts. Those JSON downloads include the answer keys.

The Compose web service binds to localhost by default. For a hosted demo, route traffic through your hosting platform to the container on port 8080. The image includes the sample run and can also read a mounted output directory. The generator and browser use separate entry points.

**Upload news** accepts pasted English text or a UTF-8 .txt file. Set the publication date, put each headline on its own first line, and separate stories with a line of three dashes. A single paragraph also works if its first sentence can serve as a headline. The adapter extracts candidate words from the text and detects topics with keywords, or you can choose one topic for the whole upload. The trained creator generates one practice edition and runs all three fixed personas. Its source references are local placeholders. Uploaded editions appear in the current tab and use a bounded in-memory server cache (latest 64). Reloading the tab clears its edition list. Server restart clears uploaded puzzles.


## Reproduce the dated news run

```sh
python3 main.py --submission-date 2027-01-01 --news-dir news --output submission
python3 check_puzzle.py submission/final-*.json
```

The December 23 practice edition lives in `news/practice/`. The eight subsequent editions use Guardian headlines and short, original article summaries with source metadata. The evaluation reads the final three dates only after the five training updates. The results and one-page report are in `submission/`.

For your own run, `--news-dir` also accepts files named `YYYY-MM-DD.txt` using the same headline, article text, and `---` separator as the browser upload. Date comes from the filename. Plain text needs no annotations or URLs and uses placeholder source references. If both formats exist for a day, the JSON file takes precedence.

## LLM-assisted creator

The optional local Ollama creator reads each article independently and proposes answers and clues, requesting more per article for smaller editions. For paraphrases, it can rebuild the clue by masking the model’s chosen answer in its source sentence. Each candidate records its origin in `candidate_evidence.json`. Python accepts a clue only if filling its single blank with its answer reconstructs a contiguous passage in the source (case-insensitive). It derives headline visibility from the article and keeps evidence for inspection. The player stays fixed. The structural search and five gameplay updates run as in offline mode.

With Ollama running and `qwen2.5:3b` installed:

```sh
python3 main.py --llm-model qwen2.5:3b --news-dir news --submission-date 2027-01-01 --output llm_submission
python3 check_puzzle.py llm_submission/final-*.json
python3 serve.py --llm-model qwen2.5:3b --output llm_submission --port 8081
```

The last command serves the LLM run and uses the model for news uploads. The batch cache keys responses by the model tag, prompt, generation settings, headline and body. Retain the cache to replay an exact experiment. Web uploads use memory only. The default Ollama address is localhost:11434. Set `CROSSWORD_OLLAMA_URL` for a different trusted instance. A missing model or unavailable service reports an error. Offline runs use the original CLI command.

For Linux Docker with Ollama bound to host loopback:

```sh
docker build -t crossword_engine .
mkdir -p llm_submission .llm-cache
docker run --rm --network host --user "$(id -u):$(id -g)" -v "$PWD/news:/app/news:ro" -v "$PWD/llm_submission:/app/result" -v "$PWD/.llm-cache:/app/.llm-cache" crossword_engine --llm-model qwen2.5:3b --news-dir news --submission-date 2027-01-01 --output result
```

After generating `llm_submission/`, run `docker compose --profile llm up --build -d web-llm` on Linux to serve the run and LLM uploads at <http://localhost:8081>.

The three final dates are held out from policy training. The initial and trained policies choose from the same generated candidates and the same seeded legal layouts. This comparison isolates the effect of gameplay updates. The dates previously appeared in offline development, and the supplied article bodies are summaries. Performance on new dates and human solvers needs separate evaluation.
