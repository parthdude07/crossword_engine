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

Supply enough candidate nouns per day for eight interlocking words. The fixture includes 16 per day. Topics are sports, entertainment, current_affairs, and other. Candidate annotations belong to the news adapter and are used only by the creator. Its extractor checks actual text occurrences and builds sentence-completion clues from them. Replace fixture editions with verified dated articles for a real-news submission. The earliest five files are training editions. The latest three are held out, including the day before submission.

## Browser desk

Run `docker compose up --build -d web`, then open <http://localhost:8080>.
To run locally, use `python3 serve.py` from this directory. The desk reads the completed run in `outputs/`. After regenerating a run, refresh the page. Use `python3 serve.py --output PATH --port 8081` for a separate run.

**Watch agents** replays the recorded attempts for one persona at a time, with pause, step and playback speed. **Play yourself** starts a separate game. Choose a numbered cell or clue, type the entry, and check it. Correct entries fill their crossings. Click a crossing again to switch entries. Human progress is kept for each edition until the page reloads. **Learning log** shows five training updates, the held-out baseline comparison and downloadable assignment artifacts. Those JSON downloads include the answer keys.

The Compose web service binds to localhost by default. For a hosted demo, route traffic through your hosting platform to the container on port 8080. The image includes the sample run and can also read a mounted output directory. The generator and browser use separate entry points.
