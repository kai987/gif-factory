"""Change the season on the existing paper stage without moving its scenery."""

from functools import lru_cache
from math import pi, sin
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps


FIELD = Path(__file__).resolve().parent / "assets" / "field.png"
# Source-art boxes and staggered autumn windows for the three vegetation layers.
FOLIAGE_REGIONS = (
    ((526, 0, 1536, 254), 4, 19),      # Canopy
    ((0, 260, 1430, 603), 9, 21),      # Distant trees and hills
    ((0, 901, 1536, 1024), 15, 16),    # Foreground lawn
)
# Native leaf outlines and lawn donor offsets from the approved field artwork.
GROUND_LEAVES = (
    (((232, 962), (244, 962), (253, 955), (265, 945), (277, 940), (286, 940),
      (298, 943), (308, 947), (315, 946), (325, 940), (329, 940), (329, 944),
      (323, 949), (314, 953), (307, 962), (300, 969), (286, 974), (269, 977),
      (257, 975), (246, 971), (240, 969), (233, 970), (231, 967)), (155, 12)),
    (((1159, 965), (1164, 966), (1169, 968), (1178, 967), (1195, 962), (1206, 962),
      (1218, 967), (1229, 974), (1238, 980), (1247, 979), (1252, 981),
      (1253, 985), (1249, 987), (1238, 987), (1229, 990), (1219, 996),
      (1207, 996), (1195, 994), (1185, 991), (1177, 985), (1171, 978),
      (1163, 973), (1157, 970), (1157, 967)), (-132, 0)),
    (((1246, 940), (1254, 938), (1263, 933), (1272, 927), (1281, 922), (1293, 919),
      (1304, 920), (1317, 924), (1327, 927), (1337, 925), (1346, 920), (1350, 922),
      (1349, 927), (1343, 931), (1333, 935), (1324, 943), (1315, 949),
      (1303, 953), (1291, 954), (1278, 952), (1264, 947), (1256, 946),
      (1248, 946), (1245, 943)), (126, 29)),
)
# Release and landing ticks, canopy release point, and flutter in stage pixels.
FALLING_LEAVES = (
    (35, 46, (454, 48), 44),
    (36, 48, (803, 114), 37),
    (37, 49, (1005, 104), 29),
)


def ramp(value, start, end):
    return max(0.0, min(1.0, (value - start) / (end - start)))


def smoothstep(value):
    return value * value * (3 - 2 * value)


def band_mask(band, start, end):
    return band.point(lambda value: round(255 * ramp(value, start, end)))


def scale_box(box, scale_x, scale_y):
    return tuple(round(value * scale) for value, scale in zip(
        box, (scale_x, scale_y, scale_x, scale_y), strict=True,
    ))


@lru_cache(maxsize=1)
def lawn_and_leaves(size):
    repairs, leaves = [], []
    with Image.open(FIELD) as source:
        field = source.convert("RGBA")
    scale_x, scale_y = size[0] / field.width, size[1] / field.height
    for outline, (dx, dy) in GROUND_LEAVES:
        x_points, y_points = zip(*outline)
        box = min(x_points) - 12, min(y_points) - 12, max(x_points) + 13, max(y_points) + 14
        left, top, right, bottom = box
        matte = Image.new("L", (right - left, bottom - top))
        ImageDraw.Draw(matte).polygon([(x - left, y - top) for x, y in outline], fill=255)
        repair_mask = matte.filter(ImageFilter.MaxFilter(19)).filter(ImageFilter.GaussianBlur(1.9))
        x, y, x_end, y_end = scale_box(box, scale_x, scale_y)
        patch_size = x_end - x, y_end - y
        donor = field.crop((left + dx, top + dy, right + dx, bottom + dy))
        repairs.append((
            donor.resize(patch_size, Image.Resampling.LANCZOS), (x, y),
            repair_mask.resize(patch_size, Image.Resampling.LANCZOS),
        ))

        leaf = field.crop(box)
        leaf.putalpha(matte.filter(ImageFilter.GaussianBlur(.55)))
        leaf = leaf.resize(patch_size, Image.Resampling.LANCZOS)
        bounds = leaf.getbbox()
        leaves.append((leaf.crop(bounds), (x + bounds[0], y + bounds[1])))
    return repairs, leaves


def remove_ground_leaves(art):
    repairs, _ = lawn_and_leaves(art.size)
    art = art.copy()
    for texture, origin, matte in repairs:
        art.paste(texture, origin, matte)
    return art


@lru_cache(maxsize=1)
def foliage_layers(size):
    with Image.open(FIELD) as field:
        scale_x, scale_y = size[0] / field.width, size[1] / field.height
        base = remove_ground_leaves(field.convert("RGBA").resize(size, Image.Resampling.LANCZOS)).convert("RGB")
    layers = []
    for index, (source_box, start, duration) in enumerate(FOLIAGE_REGIONS):
        box = scale_box(source_box, scale_x, scale_y)
        original = base.crop(box)
        hue, saturation, value = original.convert("HSV").split()
        canopy = index == 0
        # Stock hue separates vegetation from bark, sky, fences and fallen leaves.
        hue_start, hue_end = (22, 25) if canopy else (27, 31)
        sat_start, sat_end = (125, 155) if canopy else (97, 118)
        matte = ImageChops.multiply(
            band_mask(hue, hue_start, hue_end), band_mask(saturation, sat_start, sat_end),
        )
        matte = ImageChops.multiply(matte, band_mask(value, 63, 112))

        spring = Image.merge("HSV", (
            hue.point(lambda h: min(59, max(42, round(49 + (h - 30) * .62)))),
            saturation.point(lambda s: round(s * .74 + 12)),
            value.point(lambda v: round(v * .83 + 12) if canopy else min(255, v + 4)),
        )).convert("RGB")
        autumn = Image.merge("HSV", (
            hue.point(lambda h: min(35, max(27, round(30 + (h - 31) * .45)))),
            saturation.point(lambda s: min(224, round(s * .86 + 19))),
            value.point(lambda v: round(v + max(0, 236 - v) * (.46 if canopy else .37))),
        )).convert("RGB")

        delays = Image.new("L", original.size)
        delays.putdata([
            round(start + 10 * (.5 + .5 * sin(x / 99 + y / 71)) + 4 * y / original.height)
            for y in range(original.height)
            for x in range(original.width)
        ])
        layers.append((box, original, spring, autumn, matte, delays, duration))
    return layers


def falling_leaf_layer(size, tick):
    layer = Image.new("RGBA", size)
    scale_x, scale_y = size[0] / 1080, size[1] / 720
    _, pieces = lawn_and_leaves(size)
    for index, ((release, landing, start, swing), (original, origin)) in enumerate(
        zip(FALLING_LEAVES, pieces, strict=True)
    ):
        if tick < release:
            continue
        t = ramp(tick, release, landing)
        phase = 2 * pi * t
        if tick >= landing:
            leaf = original
            left, top = origin
        else:
            end_x = origin[0] + original.width / 2
            end_y = origin[1] + original.height / 2
            start_x, start_y = start[0] * scale_x, start[1] * scale_y
            x = start_x + (end_x - start_x) * t + swing * scale_x * sin(phase * 2 + index) * sin(pi * t)
            y = start_y + (end_y - start_y) * (.68 * t + .32 * t * t)
            angle = 65 * sin(phase * 1.5 + index) * sin(pi * t)
            turn = 1 - .38 * abs(sin(phase * 1.8 + index)) * sin(pi * t)
            leaf = original.resize((
                max(1, round(original.width * (.59 + .41 * t) * turn)),
                max(1, round(original.height * (.59 + .41 * t))),
            ), Image.Resampling.LANCZOS).rotate(angle, Image.Resampling.BICUBIC, expand=True)
            left, top = round(x - leaf.width / 2), round(y - leaf.height / 2)
        shade = Image.new("RGBA", (leaf.width + 6, leaf.height + 6), "#6d4729")
        alpha = ImageOps.expand(leaf.getchannel("A"), border=3)
        shade.putalpha(alpha.filter(ImageFilter.GaussianBlur(1.25)).point(lambda a: round(a * .26)))
        layer.alpha_composite(shade, (left - 1, top - 1))
        layer.alpha_composite(leaf, (left, top))
    return layer


def seasonal_background(art, tick):
    """Grade the scenery and return its foreground mask for night lighting."""
    art = remove_ground_leaves(art)
    foliage_shield = Image.new("L", art.size)
    for box, original, spring, autumn, matte, delays, duration in foliage_layers(art.size):
        # Only recolor original scenery pixels, keeping moving paper pieces in front.
        red, green, blue = ImageChops.difference(art.crop(box).convert("RGB"), original).split()
        changed = ImageChops.lighter(ImageChops.lighter(red, green), blue)
        background = changed.point(lambda delta: 255 if delta == 0 else 0)
        mask = ImageChops.multiply(matte, background)
        progress = delays.point(lambda delay: round(255 * smoothstep(ramp(tick, delay, delay + duration))))
        art.paste(Image.composite(autumn, spring, progress), box[:2], mask)
        foliage_shield.paste(mask, box[:2])

    return art, foliage_shield


def seasonal_scene(art, tick):
    art, foliage_shield = seasonal_background(art, tick)
    leaves = falling_leaf_layer(art.size, tick)
    art.alpha_composite(leaves)
    return art, ImageChops.lighter(leaves.getchannel("A"), foliage_shield)
