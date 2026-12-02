"""Bridges: an arched footbridge across a span of water."""

WARPED = {"deck": "warped_planks", "half": "warped_slab[type=bottom]",
          "curb": "stripped_warped_hyphae[axis=x]", "rail": "warped_fence", "pier": "green_terracotta"}


def arched_bridge(canvas, n, r0, r1, f, level, *, rise=4, width=3, ground=None, mats=WARPED,
                  post_every=4, headroom=4) -> set:
    """A bridge from r0 to r1 along row f (deck rows f-1..f+1 for width 3),
    arching `rise` blocks above `level` + 1 with half-slab steps, curbs and
    rails on both sides, posts every `post_every`, and piers down to
    ground(c) where it rests on land. Clears `headroom` above the deck.
    Returns the columns it covers."""
    mid, half = (r0 + r1) / 2, max(1, (r1 - r0) / 2)
    side = width // 2
    covered = set()
    for r in range(r0, r1 + 1):
        s = round(2 * rise * (1 - ((r - mid) / half) ** 2))   # deck top in half blocks
        yf = level + 1 + s // 2
        for df in range(-side, side + 1):
            if s % 2:
                canvas.put(n, r, yf, f + df, mats["half"])
            else:
                canvas.put(n, r, yf - 1, f + df, mats["deck"])
                canvas.put(n, r, yf, f + df, "air")
            for y in range(yf + 1, yf + 1 + headroom):
                canvas.put(n, r, y, f + df, "air")
        post = (r - r0) % post_every == 0 or r in (r0, r1)
        for df in (-side - 1, side + 1):
            canvas.put(n, r, yf, f + df, mats["curb"])
            canvas.put(n, r, yf + 1, f + df, mats["rail"])
            if post:
                canvas.put(n, r, yf + 2, f + df, mats["rail"])
            for y in range(yf + 2 + post, yf + 1 + headroom):
                canvas.put(n, r, y, f + df, "air")
        for df in range(-side - 1, side + 2):
            c = (r, f + df)
            covered.add(c)
            if ground and c in ground:
                for y in range(ground[c] + 1, level + 1 + s // 2 - (0 if s % 2 else 1)):
                    canvas.put(n, r, y, f + df, mats["pier"])
    return covered
