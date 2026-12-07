"""Word-search generator. Pure Python. Same seed gives same puzzle."""
import random, string

# Large-print friendly: words run right, down, or diagonally down-right only.
DIRS = [(0, 1), (1, 0), (1, 1)]

def generate(words, size=13, seed=0):
    rng = random.Random(seed)
    for attempt in range(200):
        grid = [[""] * size for _ in range(size)]
        placed = {}
        ok = True
        for w in sorted(words, key=len, reverse=True):
            spots = []
            for dr, dc in DIRS:
                for r in range(size):
                    for c in range(size):
                        er, ec = r + dr * (len(w) - 1), c + dc * (len(w) - 1)
                        if er >= size or ec >= size:
                            continue
                        if all(grid[r + dr * i][c + dc * i] in ("", w[i]) for i in range(len(w))):
                            spots.append((r, c, dr, dc))
            if not spots:
                ok = False
                break
            r, c, dr, dc = rng.choice(spots)
            for i, ch in enumerate(w):
                grid[r + dr * i][c + dc * i] = ch
            placed[w] = (r, c, dr, dc)
        if ok:
            break
    else:
        raise RuntimeError("could not place all words")
    for r in range(size):
        for c in range(size):
            if not grid[r][c]:
                grid[r][c] = rng.choice(string.ascii_uppercase)
    return grid, placed

def count_occurrences(grid, word):
    """Independent scan used to verify a puzzle: how many times word appears (3 directions)."""
    n = len(grid); total = 0
    for dr, dc in DIRS:
        for r in range(n):
            for c in range(n):
                er, ec = r + dr * (len(word) - 1), c + dc * (len(word) - 1)
                if er < n and ec < n and all(grid[r + dr * i][c + dc * i] == word[i] for i in range(len(word))):
                    total += 1
    return total
