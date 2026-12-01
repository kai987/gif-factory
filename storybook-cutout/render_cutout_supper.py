"""Compose the fixed-camera supper scene in the cut-paper storybook."""

from math import pi, sin
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter


ASSETS = Path(__file__).resolve().parent / "assets"
ART_SIZE = (1080, 720)
POSE_HOLDS = (3, 2, 2, 4, 2, 5)
POSE_X_OFFSETS = (0, 32, 32, 0, 32, 32)
TABLE_EDGE = 481
FARMER_ORIGIN = (299, 143)


def supper_room():
    with Image.open(ASSETS / "supper-interior.png") as image:
        room = image.convert("RGBA")
    with Image.open(ASSETS / "supper-soup-interior.png") as image:
        soup = image.convert("RGBA")

    # Use the original wall above the rim and preserve the approved soup dish.
    mask = Image.new("L", room.size)
    draw = ImageDraw.Draw(mask)
    draw.rounded_rectangle((886, 582, 1271, 829), radius=34, fill=255)
    draw.polygon(
        [(1023, 572), (1131, 572), (1131, 614), (1106, 609),
         (1077, 607), (1052, 608), (1023, 613)],
        fill=0,
    )
    room = Image.composite(soup, room, mask.filter(ImageFilter.GaussianBlur(7)))
    # Clear the old wisps where their narrow ends crossed the back of the bowl.
    for box, donor_shift in (((1060, 605, 1080, 624), 15), ((1088, 607, 1107, 630), 17)):
        left, top, right, bottom = box
        donor = soup.crop((left + donor_shift, top, right + donor_shift, bottom))
        tail_mask = Image.new("L", donor.size)
        ImageDraw.Draw(tail_mask).ellipse((0, 0, donor.width - 1, donor.height - 1), fill=255)
        room.paste(donor, (left, top), tail_mask.filter(ImageFilter.GaussianBlur(1.5)))
    return room.resize(ART_SIZE, Image.Resampling.LANCZOS)


def add_steam(frame, tick):
    """Float two tapered paper wisps upward from the soup surface."""
    origin = (703, 318)
    scale = 2
    size = (111, 140)
    layer = Image.new("RGBA", tuple(length * scale for length in size))
    draw = ImageDraw.Draw(layer)
    for x, phase, length, width in ((49, 4, 56, 12), (67, 16, 45, 9)):
        age = (tick + phase) % 24
        opacity = round(88 * min(1, age / 5, (24 - age) / 8))
        base = 128 - 1.7 * age
        left, right = [], []
        for index in range(25):
            height = index / 24
            y = base - height * (length + 0.45 * age)
            center = x + 9 * sin(2 * pi * height + age * 0.11) * sin(pi * height)
            center += height * (0.62 * age - 4)
            half_width = width * sin(pi * height) ** 0.8 / 2
            left.append((round((center - half_width) * scale), round(y * scale)))
            right.append((round((center + half_width) * scale), round(y * scale)))
        draw.polygon(left + right[::-1], fill=(255, 240, 210, opacity))
    frame.alpha_composite(layer.resize(size, Image.Resampling.LANCZOS), origin)


def supper_frames():
    """Return eighteen RGBA frames of the farmer drinking his soup."""
    room = supper_room()
    tabletop = room.crop((0, TABLE_EDGE, *ART_SIZE))

    frames = []
    with Image.open(ASSETS / "supper-drink-farmer.png") as atlas:
        width, height = atlas.width // 3, atlas.height // 2
        for index, (hold, offset) in enumerate(zip(POSE_HOLDS, POSE_X_OFFSETS, strict=True)):
            x, y = index % 3 * width - offset, index // 3 * height
            # Preserve the shared waist baseline and place the figure behind the table.
            farmer = atlas.crop((x + 34, y + 10, x + 462, y + 500))
            farmer = farmer.resize((304, 348), Image.Resampling.LANCZOS)
            frame = room.copy()
            alpha = farmer.getchannel("A").filter(ImageFilter.GaussianBlur(2.2))
            shadow = Image.new("RGBA", farmer.size, "#533b27")
            shadow.putalpha(alpha.point(lambda value: round(value * 0.20)))
            frame.alpha_composite(shadow, (FARMER_ORIGIN[0] + 4, FARMER_ORIGIN[1] + 5))
            frame.alpha_composite(farmer, FARMER_ORIGIN)
            frame.paste(tabletop, (0, TABLE_EDGE))
            for _ in range(hold):
                art = frame.copy()
                add_steam(art, len(frames))
                frames.append(art)
    return frames
