"""Move the hanging paper sky props independently of the stage lighting."""

from functools import lru_cache
from math import sin
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageOps


ASSETS = Path(__file__).resolve().parent / "assets"
STAGE = (1080, 720)
DAY_REPAIRS = ((55, 0, 197, 185), (207, 79, 386, 180), (582, 164, 722, 240))
NIGHT_REPAIRS = (
    (174, 101, 346, 187),
    (352, 0, 374, 88),
    (331, 67, 413, 150),
    (341, 130, 401, 163),
    (582, 164, 722, 240),
)

SUN = (
    (124, 59), (138, 83), (166, 68), (155, 102), (184, 108), (159, 118),
    (170, 151), (138, 141), (127, 171), (114, 140), (84, 152), (94, 120),
    (67, 111), (96, 103), (85, 70), (114, 85),
)
SUN_CORD = ((122, 0), (128, 0), (128, 46), (131, 67), (135, 83),
            (117, 83), (121, 67), (123, 44))
MOON_CORD = ((361, 0), (366, 0), (366, 76), (370, 82), (359, 82))
CLOUDS = (
    (
        (221, 142), (222, 135), (226, 130), (232, 126), (240, 124), (245, 118),
        (251, 115), (260, 113), (269, 114), (274, 107), (279, 101), (287, 96),
        (296, 93), (305, 93), (315, 96), (323, 102), (330, 109), (335, 114),
        (345, 115), (354, 118), (362, 124), (368, 130), (370, 137), (368, 144),
        (362, 150), (354, 154), (343, 155), (330, 154), (325, 157), (315, 160),
        (303, 162), (290, 162), (279, 160), (269, 157), (264, 157), (255, 159),
        (242, 159), (232, 156), (225, 151),
    ),
    (
        (597, 205), (599, 200), (602, 196), (608, 192), (616, 190), (623, 188),
        (630, 187), (635, 181), (642, 177), (650, 177), (657, 178), (665, 183),
        (671, 189), (680, 189), (690, 193), (698, 196), (704, 201), (704, 207),
        (701, 212), (693, 216), (683, 219), (673, 219), (666, 221), (657, 222),
        (647, 222), (635, 221), (626, 219), (616, 219), (605, 216), (599, 211),
    ),
)


def clean_day(plate):
    return repair_paper(plate, DAY_REPAIRS)


def clean_night(plate):
    return repair_paper(plate, NIGHT_REPAIRS)


def repair_paper(plate, repairs):
    # Nearby blank paper supplies the original surface grain inside the removal masks.
    texture = plate.crop((473, 120, 587, 235))
    canvas = plate.copy()
    for x, y, right, bottom in repairs:
        width, height = right - x, bottom - y
        patch = Image.new("RGBA", (width, height))
        for row, top in enumerate(range(0, height, texture.height)):
            band = ImageOps.flip(texture) if row % 2 else texture
            for column, left in enumerate(range(0, width, texture.width)):
                patch.paste(ImageOps.mirror(band) if column % 2 else band, (left, top))
        mask = Image.new("L", patch.size)
        ImageDraw.Draw(mask).rectangle(
            (5, 0 if y == 0 else 5, width - 6, height - 6), fill=255,
        )
        canvas.paste(patch, (x, y), mask.filter(ImageFilter.GaussianBlur(2.1)))
    return canvas


def traced_alpha(size, *paths):
    factor = 3
    matte = Image.new("L", (size[0] * factor, size[1] * factor))
    pen = ImageDraw.Draw(matte)
    for path in paths:
        pen.polygon([(x * factor, y * factor) for x, y in path], fill=255)
    return matte.resize(size, Image.Resampling.LANCZOS)


def extract(plate, matte):
    box = matte.getbbox()
    sprite = plate.crop(box)
    sprite.putalpha(matte.crop(box))
    return sprite, box[:2]


def round_cloud_outline(path):
    points = []
    for index, current in enumerate(path):
        previous = path[index - 1]
        following = path[(index + 1) % len(path)]
        after = path[(index + 2) % len(path)]
        for amount in (0, 1 / 3, 2 / 3):
            points.append(tuple(
                b + .5 * (
                    (c - a) * amount
                    + (2 * a - 5 * b + 4 * c - d) * amount ** 2
                    + (3 * b - a - 3 * c + d) * amount ** 3
                )
                for a, b, c, d in zip(previous, current, following, after, strict=True)
            ))
    return points


def night_cloud(sprite):
    toned = ImageOps.colorize(
        sprite.convert("L"), "#182d47", "#466d96", blackpoint=130, whitepoint=240,
    ).convert("RGBA")
    toned.putalpha(sprite.getchannel("A"))
    return toned


@lru_cache(maxsize=1)
def sky_props():
    with Image.open(ASSETS / "field.png") as image:
        day = image.convert("RGBA").resize(STAGE, Image.Resampling.LANCZOS)
    with Image.open(ASSETS / "field-night.png") as image:
        night = image.convert("RGBA").resize(STAGE, Image.Resampling.LANCZOS)

    sun = extract(day, traced_alpha(STAGE, SUN, SUN_CORD))
    moon_alpha = traced_alpha(STAGE, MOON_CORD)
    body = night.crop((342, 74, 403, 140)).getchannel("R")
    body = body.point(lambda value: round(255 * min(1, max(0, (value - 67) / 84))))
    moon_alpha.paste(body, (342, 74), body)
    moon = extract(night, moon_alpha)
    clouds = []
    for path in CLOUDS:
        sprite, origin = extract(day, traced_alpha(STAGE, round_cloud_outline(path)))
        clouds.append((sprite, night_cloud(sprite), origin))
    return sun, moon, tuple(clouds)


def ease(amount):
    amount = min(1, max(0, amount))
    return amount * amount * (3 - 2 * amount)


def celestial_offsets(tick):
    # Complete the upward trip before the other prop starts its descent.
    sun = moon = None
    if tick <= 4:
        sun = 0
    elif tick < 10:
        sun = -round(188 * ease((tick - 4) / 6))
    elif tick >= 27:
        sun = -round(188 * (1 - ease((tick - 27) / 6)))

    if 11 <= tick <= 17:
        moon = -round(151 * (1 - ease((tick - 11) / 6)))
    elif 17 < tick <= 20:
        moon = 0
    elif 20 < tick < 26:
        moon = -round(151 * ease((tick - 20) / 6))
    return sun, moon


def paste_prop(art, sprite, x, y, shadow_color):
    if y + sprite.height <= -7:
        return
    matte = ImageOps.expand(sprite.getchannel("A"), border=5)
    matte = matte.filter(ImageFilter.GaussianBlur(2.1)).point(lambda value: round(value * .33))
    shadow = Image.new("RGBA", matte.size, shadow_color)
    shadow.putalpha(matte)
    art.alpha_composite(shadow, (x - 3, y - 1))
    art.alpha_composite(sprite, (x, y))


def moving_sky(art, sky_tick, cloud_tick, light):
    sun, moon, clouds = sky_props()
    art = art.copy()
    darkness = ease((light - 4) / 11)
    shade = tuple(round(day + (night - day) * darkness) for day, night in (
        (95, 24), (58, 36), (27, 54),
    ))
    for (sprite, (x, y)), offset in zip((sun, moon), celestial_offsets(sky_tick), strict=True):
        if offset is not None:
            paste_prop(art, sprite, x, y + offset, shade)

    # The floating cardstock clouds pass in front of the hanging props.
    for index, (day, night, (x, y)) in enumerate(clouds):
        drift_x = round(cloud_tick * (.82, .78)[index])
        drift_y = round((4 - index) * (sin(cloud_tick / 24 + index) - sin(index)))
        # Both tints have the identical silhouette and alpha at every light level.
        paste_prop(art, Image.blend(day, night, darkness), x - drift_x, y + drift_y, shade)
    return art
