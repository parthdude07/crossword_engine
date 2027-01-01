"""Run five adaptive training rounds and a paired, frozen three-day evaluation."""
import argparse
from datetime import date, timedelta
import json
import re
from pathlib import Path

from check_puzzle import check
from creator import Creator, pool
from grid import cells, layouts
from llm_creator import OllamaCreator
from mock_news import edition
from news_text import parse_text
from player import LIMIT, Slot, choose, tokens


def reading_packet(articles, persona):
    sentences = []
    for article in articles:
        sentences.append(tokens(article["title"]))
        if persona == article["topic"] + "_fan":
            sentences.extend(tokens(s) for s in re.split(r"[.!?]+", article["body"]) if s.strip())
    return sentences


def play(words, articles, persona):
    key = {w["id"]: w["answer"] for w in words}
    remaining = []
    for w in words:
        down = w["direction"] == "down"
        positions = cells(w["answer"], w["row"], w["col"], int(down), int(not down))
        remaining.append(Slot(w["id"], w["clue"], tuple(positions)))
    # Only filtered, tokenized reading material and public slots reach choose().
    sentences = reading_packet(articles, persona)
    confirmed, attempts = {}, []
    solved = streak = 0
    while remaining and streak < LIMIT[persona]:
        slot, guess = choose(remaining, confirmed, sentences)
        remaining.remove(slot)
        attempts.append(dict(word=slot.id, guess=guess))
        if guess == key[slot.id]:
            confirmed.update(zip(slot.positions, guess))
            solved += 1
            streak = 0
        else:
            streak += 1
    return dict(persona=persona, attempts=attempts, gave_up=streak >= LIMIT[persona], words_solved=solved)


def puzzle(agent, candidates, cards, articles, day, name):
    grid, words = agent.select(candidates, cards)
    result = dict(puzzle_id=name, news_date=day, grid=grid, words=words,
                  plays=[play(words, articles, p) for p in LIMIT])
    errors = check(result)
    if errors:
        raise ValueError(f"{name}: {errors}")
    return result


def scores(puzzle):
    return {x["persona"]: x["words_solved"] for x in puzzle["plays"]}


def write(folder, name, value):
    (folder/name).write_text(json.dumps(value, indent=2, ensure_ascii=False)+"\n", encoding="utf8")


def report(evaluation, log):
    def metric(policy):
        values = [n for day in evaluation for n in day[policy].values()]
        return sum(5 <= n <= 6 for n in values), sum(max(5-n,n-6,0)**2 for n in values)
    baseline, final = metric("baseline"), metric("trained")
    rows = ["| Day | Initial creator | Trained creator |","|---|---|---|"]
    for d in evaluation:
        fmt = lambda key: " / ".join(str(x) for x in d[key].values())
        rows.append(f"| {d['date']} | {fmt('baseline')} | {fmt('trained')} |")
    estimates = log[-1]["after"]
    return f"""# What the creator learned

The creator builds eight crossing entries from the day's headlines and article details. A bounded backtracking search explores different mixes of both. It rejects illegal crossings and side-by-side contact, then scores complete grids using estimated solve probabilities. Its objective weights both the total squared distance outside 5–6 and the worst persona's expected penalty.

I chose cloze clues and lexical retrieval so every guess can be audited against the text available to that reader. The news adapter provides annotated candidate nouns. A missing word and its surrounding news detail form a clue. Generating grids with a language model would still require a structural solver or repair step. A larger learned player would introduce another source of variation into a five-round experiment.

All four feature groups started with a 70% solve estimate. Each attempted entry updated its group's success or failure count. Across the five rounds, the estimated probability for an outside-specialty headline ended at {estimates['headline/outside']:.0%}, and for an outside-specialty article detail at {estimates['detail/outside']:.0%}. Early exits leave unseen entries unlabeled.

## Held-out results

Scores are sports / entertainment / current affairs, out of eight. Both policies chose from identical candidate layouts for each date. The player and trained policy stayed fixed throughout evaluation.

{chr(10).join(rows)}

The initial policy reached the target in **{baseline[0]}/9** plays and the trained policy in **{final[0]}/9**. Total squared distance outside the band changed from **{baseline[1]} to {final[1]}** (lower is better). Three editions and one fixed player give limited evidence about performance on new readers.

## Limits

The player retrieves matching phrases, uses confirmed letters, and attempts its most confident guess first. Human players bring outside knowledge, recognize paraphrases, revisit guesses, and can carry incorrect crossing letters. The selector approximates solves as independent and omits give-up streaks in its prediction. The referee enforces those streaks during actual play. The bundled editions are fictional and their links are placeholders.
"""


def read_edition(folder, day):
    path = folder/f"{day}.json"
    if path.is_file():
        return json.loads(path.read_text(encoding="utf8"))
    plain = folder/f"{day}.txt"
    if plain.is_file():
        return parse_text({"text": plain.read_text(encoding="utf-8-sig"), "date": day})
    raise ValueError(f"Missing news for {day}. Supply {path.name} or {plain.name}.")


def run(submission, folder, news_dir=None, seed=17, model=None):
    folder.mkdir(parents=True, exist_ok=True)
    creator, baseline = Creator(), Creator()
    log, evaluation, artifacts = [], [], {}
    evidence = {}
    for i in range(8):
        day = (submission-timedelta(days=8-i)).isoformat()
        articles = read_edition(news_dir, day) if news_dir else edition(i, submission)
        cards = pool(articles, day, model)
        if model:
            evidence[day] = {w:dict(clue=c["clue"], evidence=c["evidence"], clue_origin=c["clue_origin"], source=c["source"])
                             for w,c in cards.items()}
        if len(cards) < 8:
            raise ValueError(f"{day} has fewer than eight usable entries; add more news text.")
        candidates = list(layouts(cards, seed+i))
        if not candidates:
            raise ValueError(f"No eight-word grid found for {day} from {len(cards)} candidates")
        name = f"train-{i+1}" if i < 5 else f"final-{i-4}"
        result = puzzle(creator, candidates, cards, articles, day, name)
        print(name, day, scores(result), flush=True)
        if i < 5:
            before = creator.estimates()
            observed = creator.learn(cards, result["words"], result["plays"])
            log.append(dict(round=i+1, date=day, scores=scores(result), before=before,
                            observed_success_failure=observed, after=creator.estimates(),
                            headline_entries=sum(cards[w["answer"]]["headline"] for w in result["words"]),
                            words=result["words"], plays=result["plays"]))
        else:
            comparison = puzzle(baseline, candidates, cards, articles, day, name)
            evaluation.append(dict(date=day, layouts=len(candidates), baseline=scores(comparison),
                                   trained=scores(result)))
            artifacts[name+".json"] = result
    artifacts.update({"improvement_log.json": log, "evaluation.json":
                      dict(input_mode="supplied news" if news_dir else "synthetic", seed=seed,
                           submission_date=submission.isoformat(), days=evaluation)})
    artifacts["evaluation.json"]["candidate_generator"] = {"method":"ollama","model":model.model} if model else {"method":"offline"}
    if model:
        artifacts["candidate_evidence.json"] = evidence
    for name, artifact in artifacts.items():
        write(folder, name, artifact)
    summary = report(evaluation, log)
    if news_dir:
        summary = summary.replace("The news adapter provides annotated candidate nouns.",
                                  "The engine uses supplied candidate annotations when available and ranks words from the text otherwise.")
        summary = summary.replace("The bundled editions are fictional and their links are placeholders.",
                                  "Specialists read the supplied article bodies. The bundled real-news experiment uses short factual summaries.")
    if model:
        summary = summary.replace("The news adapter provides annotated candidate nouns.", "").replace(
            "The engine uses supplied candidate annotations when available and ranks words from the text otherwise.", "")
        summary += f"\nThe candidate generator was Ollama ({model.model}). Every accepted filled clue matched an article passage. Both policies shared the resulting pool. The paired scores measure selection-policy learning with this generator fixed.\n"
    (folder/"report.md").write_text(summary, encoding="utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--submission-date", type=date.fromisoformat, default=date.today())
    parser.add_argument("--output", type=Path, default=Path("outputs"))
    parser.add_argument("--news-dir", type=Path, help="Eight dated .txt editions or JSON article lists")
    parser.add_argument("--seed", type=int, default=17)
    parser.add_argument("--llm-model", help="Installed Ollama model for grounded clue generation")
    parser.add_argument("--llm-cache", type=Path, default=Path(".llm-cache"))
    args = parser.parse_args()
    run(args.submission_date, args.output, args.news_dir, args.seed,
        OllamaCreator(args.llm_model, args.llm_cache) if args.llm_model else None)
