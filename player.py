"""Frozen retrieval player. Its interface contains no grading key."""
from dataclasses import dataclass
import re

LIMIT = {"sports_fan": 3, "entertainment_fan": 4, "current_affairs_fan": 6}


@dataclass(frozen=True)
class Slot:
    id: str
    clue: str
    positions: tuple


def tokens(s):
    return re.findall(r"[A-Z]+", s.upper())


def choose(remaining, confirmed, sentences):
    """Retrieve matching sentences and rank possible fills by lexical context."""
    best = None
    for slot in remaining:
        prefix, suffix = slot.clue.split("___")
        before, after = tokens(prefix), tokens(suffix)
        context = set(before + after)
        fixed = [(i, confirmed[p]) for i, p in enumerate(slot.positions) if p in confirmed]
        guess, confidence = "", 0
        if len(fixed) == len(slot.positions):
            guess, confidence = "".join(ch for i, ch in fixed), 2
        else:
            for sentence in sentences:
                overlap = len(context.intersection(sentence)) / max(1, len(context))
                if overlap < 0.32:
                    continue
                for i, word in enumerate(sentence):
                    if len(word) != len(slot.positions) or word in context or any(word[j] != ch for j,ch in fixed):
                        continue
                    left = bool(before and i and sentence[i-1] == before[-1])
                    right = bool(after and i+1 < len(sentence) and sentence[i+1] == after[0])
                    score = overlap + 0.2*(left+right) + 0.04*len(fixed)
                    if score > confidence:
                        guess, confidence = word, score
        if best is None or confidence > best[0]:
            best = confidence, slot, guess
    return best[1], best[2]
