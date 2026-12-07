from bridge import image
from bridge.commands import mural_boxes
from bridge.survey import png


def test_png_round_trip():
    rows = [[(10 * x, 20 * y, 5) for x in range(7)] for y in range(4)]
    w, h, back = image.decode_png(png(rows, scale=1))
    assert (w, h) == (7, 4) and back == rows


def test_exact_block_colours_match_themselves():
    p = image.Palette()
    for name in ("white_concrete", "blue_concrete", "green_terracotta", "yellow_wool"):
        assert p.nearest(image.BLOCK_COLOURS[name])[0] == name


def test_dither_keeps_size_and_uses_palette_blocks():
    rows = [[(x * 8, 120, 255 - x * 8) for x in range(32)] for _ in range(6)]
    for dither in (True, False):
        out = image.to_blocks(rows, dither=dither)
        assert len(out) == 6 and len(out[0]) == 32
        assert all(b in image.BLOCK_COLOURS for row in out for b in row)


def test_mural_stands_up_facing_the_player_with_runs_merged():
    blocks = [["red_wool", "red_wool", "blue_wool"],   # top row
              ["white_wool"] * 3]                      # bottom row
    boxes = mural_boxes(blocks, up=2, back="smooth_quartz")
    assert boxes[0] == (-1, 2, 1, 1, 3, 1, "smooth_quartz")
    assert (-1, 3, 0, 0, 3, 0, "red_wool") in boxes      # top row is higher
    assert (1, 3, 0, 1, 3, 0, "blue_wool") in boxes      # its right end on the player's right
    assert (-1, 2, 0, 1, 2, 0, "white_wool") in boxes    # one box for the whole bottom run
