"""A three-frame paper turn between two frozen storybook pages."""

from math import pi, sin

from PIL import Image


def _color_strip(stops):
    """Build a one-row RGBA gradient from normalized positions and colors."""
    strip = Image.new("RGBA", (256, 1))
    colors = []
    for index in range(256):
        position = index / 255
        for (left, start), (right, end) in zip(stops, stops[1:]):
            if position <= right:
                amount = (position - left) / (right - left)
                colors.append(
                    tuple(round(a + (b - a) * amount) for a, b in zip(start, end))
                )
                break
    strip.putdata(colors)
    return strip


PAPER_BACK = _color_strip(
    (
        (0.00, (200, 171, 132, 255)),
        (0.17, (241, 221, 183, 255)),
        (0.41, (255, 247, 221, 255)),
        (0.71, (247, 231, 196, 255)),
        (0.97, (214, 186, 147, 255)),
        (1.00, (231, 206, 167, 255)),
    )
)
PRINTED_SHADE = _color_strip(
    (
        (0.00, (67, 41, 24, 0)),
        (0.45, (67, 41, 24, 9)),
        (1.00, (67, 41, 24, 87)),
    )
)
CAST_SHADOW = _color_strip(
    (
        (0.00, (56, 35, 21, 112)),
        (0.26, (56, 35, 21, 58)),
        (0.68, (56, 35, 21, 12)),
        (1.00, (56, 35, 21, 0)),
    )
)


def _turn_frame(old, new, progress):
    width, height = old.size
    frame = new.copy()
    curl = sin(pi * progress)
    resample = Image.Resampling.BICUBIC

    for y in range(height):
        vertical = (y + 0.5) / height
        arc = sin(pi * vertical)
        crease = round(width * (1 - progress + curl * (0.22 * (vertical - 0.5) + 0.015 * arc)))
        front_width = max(1, round(width * 0.045 * curl * (0.88 + 0.16 * arc)))
        back_width = max(1, round(width * 0.125 * curl * (0.65 + 0.32 * vertical + 0.15 * arc)))
        shadow_width = max(1, round(width * 0.048 * curl * (0.73 + 0.27 * vertical)))
        flat_edge = max(0, crease - front_width)
        free_edge = crease + back_width

        # The new page stays fixed under the shade cast by the raised leaf.
        frame.alpha_composite(CAST_SHADOW.resize((shadow_width, 1), resample), (free_edge, y))
        frame.paste(old.crop((0, y, flat_edge, y + 1)), (0, y))

        # Compress the printed edge as it curves away. The rest of the visible
        # flap is the warm, unprinted back of the turning sheet.
        source_edge = min(width, flat_edge + round(front_width * 2.25))
        front = old.crop((flat_edge, y, source_edge, y + 1)).resize((front_width, 1), resample)
        front.alpha_composite(PRINTED_SHADE.resize((front_width, 1), resample))
        frame.paste(front, (flat_edge, y))
        frame.paste(PAPER_BACK.resize((back_width, 1), resample), (crease, y))

    return frame


def turn_frames(old, new):
    """Return three RGBA in-between frames for a 0.5-second turn at 6 fps."""
    if old.size != new.size:
        raise ValueError("The two storybook pages must have the same dimensions")
    old = old.convert("RGBA")
    new = new.convert("RGBA")
    return [_turn_frame(old, new, progress) for progress in (0.24, 0.54, 0.84)]
