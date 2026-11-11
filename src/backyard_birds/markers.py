"""Pixel-exact, bottom-aligned rarity symbols shared by both dashboard profiles."""

from PIL import ImageDraw


def draw_rarity_star(draw: ImageDraw.ImageDraw, left: int, bottom: int,
                     size: int = 12, *, filled: bool = True) -> None:
    # Both styles have identical outer bounds, including the two bottom tips.
    shape = [(6, 0), (8, 4), (12, 4), (9, 7), (10, 12),
             (6, 9), (2, 12), (3, 7), (0, 4), (4, 4)]
    points = [(round(left+x*size/12), round(bottom-size+y*size/12)) for x, y in shape]
    draw.polygon(points, fill="black" if filled else "white", outline="black",
                 width=max(1, size//12))
