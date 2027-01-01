"""Shared parsing and candidate ranking for unannotated news editions."""
from datetime import date
import re

MAX_TEXT = 20000
TOPIC_WORDS = {
    "sports": "cricket football sports match cup coach scored wicket league team race final goal relay stadium".split(),
    "entertainment": "film movie concert music opera theatre theater album singer actor festival cinema ballet choir".split(),
    "current_affairs": "politics government council election business tech technology bank economy minister budget tax software".split(),
}
STOP = set("""
about according across after again against ahead all almost already also amid among and
announced another anything are around back backs been before behind being best between both
but can could days despite did does down during each eldest else end ever every everyone
everything final finest firms first for from further gets guide had has have held her hers him
his hits how into its kind last lead least leaves like likely look looks made make making many
may more most much must near new news not now off one only onto other our out over own part
puts report reported review said says see seen she should show shows since some still such
taken takes than that the their them then there these they things this those through today two
ultimate under until upon used using very wants was watch were what when where which while who
whose why will with would years yesterday yet you your
""".split())


def candidates(text):
    # Internal capital letters in newspaper prose often identify people, teams and places.
    # Rank each token once; stable ties retain the author's word order.
    scores = {}
    for match in re.finditer(r"\b[A-Za-z]{3,9}\b", text):
        word = match.group()
        if word.lower() in STOP:
            continue
        score = int(word.isupper()) * 2 + int(word.istitle() and match.start() > 0) * 3
        score += int(4 <= len(word) <= 7)
        key = word.upper()
        scores[key] = max(scores.get(key, 0), score)
    return sorted(scores, key=scores.get, reverse=True)


def parse_text(request):
    text = request.get("text")
    if not isinstance(text, str) or not text.strip() or len(text) > MAX_TEXT:
        raise ValueError("Enter up to 20,000 characters of English news text.")
    try:
        day = date.fromisoformat(request.get("date", "")).isoformat()
    except (TypeError, ValueError):
        raise ValueError("Choose the publication date of the news.") from None
    topic = request.get("topic", "auto")
    if topic not in ("auto", "other", *TOPIC_WORDS):
        raise ValueError("Choose a valid news topic.")
    stories = [s.strip() for s in re.split(r"(?m)^\s*---\s*$", text) if s.strip()]
    if not 1 <= len(stories) <= 12:
        raise ValueError("Include between one and twelve stories per edition.")
    articles = []
    for i, story in enumerate(stories):
        lines = [line.strip() for line in story.splitlines() if line.strip()]
        title, body = lines[0], " ".join(lines[1:])
        if not body:
            parts = re.split(r"(?<=[.!?])\s+", title, maxsplit=1)
            title, body = parts[0], " ".join(parts[1:])
        if len(title) > 400:
            raise ValueError("Put a short headline on the first line, followed by the article text.")
        words = set(re.findall(r"[a-z]+", story.lower()))
        beat = topic
        if topic == "auto":
            matches = {k:len(words.intersection(v)) for k,v in TOPIC_WORDS.items()}
            beat = max(matches, key=matches.get) if any(matches.values()) else "other"
        articles.append(dict(title=title, body=body, topic=beat, published_date=day,
                             url=f"https://upload.invalid/{day}/story/{i+1}"))
    return articles
