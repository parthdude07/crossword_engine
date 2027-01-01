"""Candidate extraction, grounded cloze clues, and adaptive layout selection."""
import re
from grid import render
from news_text import candidates
from player import LIMIT


def pool(articles, day, model=None):
    cards = {}
    for article in articles:
        if article["published_date"] != day:
            raise ValueError(f"Mixed publication dates in {day}")
        if article["topic"] not in {"sports","entertainment","current_affairs","other"}:
            raise ValueError(f"Unknown topic in {article}")
        if model:
            target = max(4, (16 + len(articles) - 1) // len(articles))
            for word, proposal in model.propose(article, target).items():
                if word not in cards:
                    headline = bool(re.search(r"\b"+word+r"\b", article["title"], re.I))
                    cards[word] = dict(**proposal, headline=headline, topic=article["topic"],
                                       extracted=True, source={k:article[k] for k in ("title","url","published_date")})
            continue
        options = article.get("candidates")
        if options is None:
            options = candidates(article["title"])[:7] + candidates(article["body"])[:8]
        for word in options:
            if not re.fullmatch("[A-Z]{3,9}", word) or word in cards:
                continue
            pattern = re.compile(r"\b" + word + r"\b", re.I)
            headline = bool(pattern.search(article["title"]))
            sentences = [article["title"]] if headline else re.split(r"(?<=[.!?])\s+",article["body"])
            for sentence in sentences:
                if not pattern.search(sentence):
                    continue
                clue = pattern.sub("___", sentence)
                if not headline and article.get("candidates") is not None:
                    clue = article["title"] + " — " + clue
                if clue.count("___") != 1 or word in re.sub("[^A-Z]", "", clue.upper()):
                    continue
                cards[word] = dict(headline=headline, topic=article["topic"], clue=clue,
                                   extracted=article.get("candidates") is None,
                                   source={k: article[k] for k in ("title","url","published_date")})
                break
    return cards


def group(card, persona):
    access = "headline" if card["headline"] else "detail"
    match = "specialty" if persona == card["topic"] + "_fan" else "outside"
    return access + "/" + match


class Creator:
    def __init__(self):
        # Two weak pseudo-observations per condition, before any play.
        self.counts = {a+"/"+m: [1.4, 0.6] for a in ("headline","detail") for m in ("specialty","outside")}

    def estimates(self):
        return {k: round(s/sum((s,f)), 6) for k,(s,f) in self.counts.items()}

    def select(self, candidates, cards):
        probabilities = self.estimates()

        # An entry printed verbatim in a different visible clue spoils the puzzle.
        # Precompute the pairs once per edition for automatically extracted cards.
        spoiled = {w: set(re.findall(r"\b[A-Z]{3,9}\b", c["clue"].upper())) & cards.keys()
                   for w,c in cards.items() if c["extracted"]}

        def cost(layout):
            penalties = []
            for persona in LIMIT:
                # Poisson-binomial distribution of total solved, ignoring early exit.
                dist = [1.]
                for w in layout:
                    p = probabilities[group(cards[w], persona)]
                    previous = dist
                    dist = [v*(1-p) for v in previous] + [0.]
                    for j, mass in enumerate(previous, 1):
                        dist[j] += mass*p
                penalties.append(sum(v * max(5-i, i-6, 0)**2 for i,v in enumerate(dist)))
            story_count = len({cards[w]["source"]["url"] for w in layout})
            leaks = sum(len(spoiled[w].intersection(layout)) for w in layout if w in spoiled)
            return leaks, round(sum(penalties) + max(penalties), 9), -story_count

        grid, words = render(min(candidates, key=cost), cards)
        return grid, words

    def learn(self, cards, words, plays):
        by_id = {w["id"]: w["answer"] for w in words}
        observations = {key: [0,0] for key in self.counts}
        for play in plays:
            for attempt in play["attempts"]:
                word = by_id[attempt["word"]]
                bucket = group(cards[word], play["persona"])
                index = int(attempt["guess"] != word)
                observations[bucket][index] += 1
                self.counts[bucket][index] += 1
        return observations
