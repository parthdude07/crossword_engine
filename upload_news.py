"""Turn unannotated news text into a temporary edition for the browser desk."""
from secrets import token_hex

from creator import Creator, pool
from grid import layouts
from main import puzzle

from news_text import parse_text


def generate(request, rounds, model=None):
    articles = parse_text(request)
    day = articles[0]["published_date"]
    cards = pool(articles, day, model)
    if len(cards) < 8:
        raise ValueError("Too few distinct usable words. Add more article text or another story.")
    agent = Creator()
    for row in rounds:
        for key, (hits, misses) in row["observed_success_failure"].items():
            agent.counts[key][0] += hits
            agent.counts[key][1] += misses
    # Spread a bounded candidate set across stories to keep interactive search responsive.
    by_story = [[w for w, card in cards.items() if card["source"]["url"] == a["url"]] for a in articles]
    order = dict.fromkeys(words[j] for j in range(max(map(len, by_story)))
                          for words in by_story if j < len(words))
    cards = {w:cards[w] for w in list(order)[:64]}
    grids = list(layouts(cards, seed=17, trials=16, budget=65))
    if not grids:
        raise ValueError("These words did not form eight connected entries. Add more text and try again.")
    return puzzle(agent, grids, cards, articles, day, "upload-"+token_hex(16))
