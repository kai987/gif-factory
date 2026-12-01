"""Paper sweat drops and a registered startled expression for the field scene."""

from functools import lru_cache

from PIL import Image, ImageDraw, ImageFilter, ImageOps


TEMPLES = ((329, 334), (292, 306), (277, 294), (321, 318), (336, 344), (325, 329))
SWEAT_RELEASES = (1, 4, 8, 11, 14, 18, 21, 25, 27)
FACE_ORIGINS = {4: (301, 333), 5: (292, 318)}
FACE_SIZE = (36, 44)
DETAIL_SCALE = 4


def scaled(box):
    return tuple(round(value * DETAIL_SCALE) for value in box)


@lru_cache(maxsize=12)
def sweat_piece(width, height):
    piece = Image.new("RGBA", scaled((width, height)))
    draw = ImageDraw.Draw(piece)
    draw.polygon(
        [scaled((width * .50, .3)), scaled((width * .12, height * .58)),
         scaled((width * .89, height * .58))],
        fill="#7cb9c8",
    )
    draw.ellipse(scaled((.3, height * .38, width - .7, height - .7)), fill="#7cb9c8")
    draw.arc(
        scaled((.9, height * .44, width - 1.2, height - 1.2)),
        350, 115, fill="#6099aa", width=2,
    )
    draw.ellipse(
        scaled((width * .29, height * .49, width * .45, height * .70)),
        fill="#bfe0df",
    )
    return piece.resize((width, height), Image.Resampling.LANCZOS)


def add_sweat(art, tick):
    for release in SWEAT_RELEASES:
        age = tick - release
        if not 0 <= age <= 5:
            continue
        x, y = TEMPLES[release % len(TEMPLES)]
        x += 4 + 5 * age
        y += round(1 + 2.4 * age + 2.5 * age ** 2)
        width, height = (8, 12) if release % 2 else (7, 10)
        piece = sweat_piece(width, height).copy()
        opacity = (0.8, 1.0, 1.0, .92, .69, .31)[age]
        piece.putalpha(piece.getchannel("A").point(lambda value: round(value * opacity)))
        shadow_alpha = ImageOps.expand(piece.getchannel("A"), border=3)
        shadow_alpha = shadow_alpha.filter(ImageFilter.GaussianBlur(1.1))
        shadow = Image.new("RGBA", shadow_alpha.size, "#695246")
        shadow.putalpha(shadow_alpha.point(lambda value: round(value * .21)))
        art.alpha_composite(shadow, (x - width // 2 - 2, y - 2))
        art.alpha_composite(piece, (x - width // 2, y))


def cover_old_brows(face, pose_index):
    # Sample clean cardstock from between the eyes, staying within this face.
    skin = face.crop((21, 16, 25, 22))
    far_right = 32 if pose_index == 5 else 34
    for box in ((7, 7, 24, 16), (25, 10, far_right, 18)):
        left, top, right, bottom = box
        width, height = right - left, bottom - top
        matte = Image.new("L", scaled((width, height)))
        ImageDraw.Draw(matte).rounded_rectangle(
            scaled((.4, .3, width - .4, height - .3)), radius=6, fill=255,
        )
        matte = matte.resize((width, height), Image.Resampling.LANCZOS).filter(ImageFilter.GaussianBlur(.45))
        face.paste(skin.resize((width, height), Image.Resampling.BICUBIC), (left, top), matte)


def draw_startled_expression(face, pose_index):
    cover_old_brows(face, pose_index)
    details = Image.new("RGBA", scaled(FACE_SIZE))
    draw = ImageDraw.Draw(details)
    near = (10.1, 16.2, 21.5, 28.9)
    far = (24.2, 18.9, 30.7, 29.5)
    for eye, pupil in ((near, (15.4, 18.9, 19.6, 26.7)), (far, (26.9, 21.2, 30, 27.6))):
        draw.ellipse(scaled(eye), fill="#f7dfb7", outline="#bd8b63", width=3)
        draw.ellipse(scaled(pupil), fill="#34221a")
    draw.ellipse(scaled((16.2, 20.0, 17.6, 21.6)), fill="#edd2a9")
    draw.ellipse(scaled((27.5, 22.1, 28.5, 23.2)), fill="#edd2a9")

    for points in (
        ((9.9, 9), (12.6, 6.0), (16.2, 5.5), (20.8, 7.2)),
        ((25.4, 9.3), (27.6, 7.5), (30.2, 8.1)),
    ):
        draw.line([scaled(point) for point in points], fill="#5a3d2a", width=9, joint="curve")
        for x, y in (points[0], points[-1]):
            draw.ellipse(scaled((x - 1.05, y - 1.05, x + 1.05, y + 1.05)), fill="#5a3d2a")

    draw.ellipse(scaled((8.7, 27.7, 22.7, 42.0)), fill="#663e31")
    draw.ellipse(scaled((10.0, 28.5, 21.5, 40.8)), fill="#462720")
    draw.ellipse(scaled((12.0, 36.3, 20.1, 40.8)), fill="#ac6651")
    face.alpha_composite(details.resize(face.size, Image.Resampling.LANCZOS))


def hoeing_accents(art, pose_index, tick, shock=0.0):
    """Return new art, with the same source pose and motion tick at a page seam."""
    result = art.copy()
    if shock > 0:
        x, y = FACE_ORIGINS[pose_index]
        original = result.crop((x, y, x + FACE_SIZE[0], y + FACE_SIZE[1]))
        startled = original.copy()
        draw_startled_expression(startled, pose_index)
        result.paste(Image.blend(original, startled, min(1.0, shock)), (x, y))
    add_sweat(result, tick)
    return result
