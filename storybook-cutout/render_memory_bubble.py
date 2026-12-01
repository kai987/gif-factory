"""Play the actual paper-cut collision as the waiting farmer's memory."""

from functools import lru_cache

from PIL import Image, ImageDraw, ImageFilter, ImageOps


CARD_POSITION = (477, 166)
CARD_SIZE = (472, 233)
VIEW_POSITION = (23, 20)
VIEW_SIZE = (416, 171)
COLLISION_CROP = (470, 371, 1005, 610)

# Each pass starts just before the rabbit enters the crop and lingers on impact.
MEMORY_PASS = (7, 8, 8, 9, 10, 11, 12, 12, 13)


@lru_cache(maxsize=1)
def paper_masks():
    scale = 3

    def box(rect):
        return tuple(value * scale for value in rect)

    outer = Image.new("L", box(CARD_SIZE))
    draw = ImageDraw.Draw(outer)
    draw.rounded_rectangle(box((8, 10, 454, 201)), radius=43 * scale, fill=255)
    for lobe in ((59, 5, 135, 48), (158, 2, 233, 47), (258, 1, 341, 50), (352, 7, 422, 55)):
        draw.ellipse(box(lobe), fill=255)
    draw.ellipse(box((211, 199, 232, 216)), fill=255)
    draw.ellipse(box((226, 218, 237, 227)), fill=255)
    outer = outer.resize(CARD_SIZE, Image.Resampling.LANCZOS)

    window = Image.new("L", box(VIEW_SIZE))
    ImageDraw.Draw(window).rounded_rectangle(
        box((0, 0, VIEW_SIZE[0], VIEW_SIZE[1])), radius=26 * scale, fill=255,
    )
    return outer, window.resize(VIEW_SIZE, Image.Resampling.LANCZOS)


def replay_frame(bump, tick):
    if tick < 18:
        frame = MEMORY_PASS[min(max(0, tick - 6), len(MEMORY_PASS) - 1)]
        return bump[frame].crop(COLLISION_CROP)
    if tick < 21:
        return Image.blend(
            bump[13].crop(COLLISION_CROP),
            bump[7].crop(COLLISION_CROP),
            (0.19, 0.55, 0.88)[tick - 18],
        )
    frame = MEMORY_PASS[min(tick - 21, len(MEMORY_PASS) - 1)]
    return bump[frame].crop(COLLISION_CROP)


def memory_bubble(art, bump, tick, light):
    """Overlay a card at a shared waiting tick, leaving the page seams exact."""
    if tick < 4 or tick >= 34:
        return art

    opacity = {4: 0.33, 5: 0.77, 32: 0.76, 33: 0.32}.get(tick, 1.0)
    outer, window = paper_masks()
    card = Image.new("RGBA", CARD_SIZE)
    edge = Image.new("RGBA", CARD_SIZE, "#b49268")
    edge.putalpha(outer)
    card.alpha_composite(edge, (1, 3))
    surface = Image.new("RGBA", CARD_SIZE, "#f9ecd0")
    surface.putalpha(outer)
    card.alpha_composite(surface)

    clip = ImageOps.fit(replay_frame(bump, tick), VIEW_SIZE, Image.Resampling.LANCZOS)
    clip.putalpha(window)
    card.alpha_composite(clip, VIEW_POSITION)
    card.putalpha(card.getchannel("A").point(lambda value: round(value * opacity)))
    shadow = Image.new("RGBA", CARD_SIZE, "#493828")
    shadow.putalpha(
        card.getchannel("A").filter(ImageFilter.GaussianBlur(3)).point(lambda value: round(value * 0.32))
    )
    result = art.copy()
    x, y = CARD_POSITION
    result.alpha_composite(shadow, (x + 3, y + 5))
    result.alpha_composite(card, CARD_POSITION)
    return result
