"""Bounded backtracking over interlocking entries on a movable 9x9 canvas."""
import random

SIZE = 9


def cells(word, row, col, dr, dc):
    return [(row + i * dr, col + i * dc) for i in range(len(word))]


def extensions(word, board, axes, bounds):
    tried = set()
    for (r, c), letter in board.items():
        for i, ch in enumerate(word):
            if ch != letter:
                continue
            for dr, dc in ((1, 0), (0, 1)):
                row, col = r-i*dr, c-i*dc
                start = (row, col, dr, dc)
                if start in tried:
                    continue
                tried.add(start)
                end_r, end_c = row+(len(word)-1)*dr, col+(len(word)-1)*dc
                top, left, bottom, right = bounds
                if max(end_r,bottom)-min(row,top) >= SIZE or max(end_c,right)-min(col,left) >= SIZE:
                    continue
                if (row-dr,col-dc) in board or (end_r+dr,end_c+dc) in board:
                    continue
                coords = cells(word, *start)
                for pos, char in zip(coords, word):
                    y, x = pos
                    if pos in board:
                        if axes[pos] & (1+dr) or board[pos] != char:
                            break
                    elif (y+dc,x+dr) in board or (y-dc,x-dr) in board:
                        break
                else:
                    yield start


def layouts(cards, seed, trials=48, budget=180):
    rng = random.Random(seed)
    for trial in range(trials):
        order = list(cards)
        # Explore a spread of headline/detail mixes independently of learning.
        bias = (trial % 7 - 3) / 4
        order.sort(key=lambda w: rng.random() + bias * cards[w]["headline"])
        first = order[0]
        root = (0, 0, 0, 1)
        nodes = 0

        def search(placed, board, axes):
            nonlocal nodes
            if len(placed) == 8:
                return placed
            rows, cols = zip(*board)
            bounds = min(rows), min(cols), max(rows), max(cols)
            for word in order:
                if word in placed:
                    continue
                for start in extensions(word, board, axes, bounds):
                    if nodes >= budget:
                        return None
                    nodes += 1
                    locations = cells(word, *start)
                    updated_axes = axes.copy()
                    for pos in locations:
                        updated_axes[pos] = axes.get(pos, 0) | (1 + start[2])
                    found = search({**placed, word: start}, board | dict(zip(locations, word)), updated_axes)
                    if found:
                        return found
            return None

        locations = cells(first, *root)
        result = search({first: root}, dict(zip(locations, first)), dict.fromkeys(locations, 1))
        if result:
            yield result


def render(layout, cards):
    top = min(r for r, c, dr, dc in layout.values())
    left = min(c for r, c, dr, dc in layout.values())
    board = [["#"] * SIZE for _ in range(SIZE)]
    numbers = {pos: i for i, pos in enumerate(sorted({v[:2] for v in layout.values()}), 1)}
    entries = []
    for word, (r, c, dr, dc) in sorted(layout.items(), key=lambda pair: pair[1]):
        for pos, char in zip(cells(word, r-top, c-left, dr, dc), word):
            board[pos[0]][pos[1]] = char
        card = cards[word]
        entries.append(dict(id=f"{numbers[r,c]}{'D' if dr else 'A'}",
                            direction="down" if dr else "across", row=r-top+1, col=c-left+1,
                            answer=word, clue=card["clue"], topic=card["topic"], source=card["source"]))
    return ["".join(row) for row in board], entries
