"""Build the fixed-camera field time lapses for pages five and six."""

from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps


ASSETS = Path(__file__).resolve().parent / "assets"
FRAME_COUNT = 18
WEEDS_MATURE_FRAME = 15

# Atlas cell, root x/y, height on page five, mature height, width multiplier, delay.
# Farther rows go down first, keeping the foreground stems distinct.
PATCHES = (
    (2, 24, 426, 32, 130, 1.03, 0),
    (4, 138, 415, 26, 146, 0.96, 2),
    (0, 235, 432, 38, 184, 0.95, 1),
    (1, 343, 426, 29, 151, 1.00, 2),
    (5, 472, 418, 25, 165, 1.03, 1),
    (3, 598, 431, 37, 163, 0.90, 0),
    (0, 676, 436, 31, 120, 1.04, 3),
    (3, 56, 482, 53, 224, 1.10, 1),
    (5, 149, 472, 52, 250, 0.93, 0),
    (1, 250, 486, 64, 263, 1.14, 1),
    (4, 366, 475, 46, 214, 0.95, 3),
    (2, 453, 487, 68, 280, 1.10, 0),
    (0, 573, 488, 72, 306, 0.99, 2),
    (5, 676, 475, 45, 206, 1.04, 1),
)


def ease(frame, first, last):
    progress = max(0.0, min(1.0, (frame - first) / (last - first)))
    return progress * progress * (3 - 2 * progress)


def load_rgba(filename, size):
    with Image.open(ASSETS / filename) as image:
        return image.convert("RGBA").resize(size, Image.Resampling.LANCZOS)


def beds_only(day, filename):
    edit = load_rgba(filename, day.size)
    mask = Image.new("L", day.size)
    ImageDraw.Draw(mask).polygon(
        [(0, 385), (275, 382), (552, 382), (737, 384),
         (732, 443), (675, 483), (545, 496), (0, 497)],
        fill=255,
    )
    return Image.composite(edit, day, mask.filter(ImageFilter.GaussianBlur(10)))


def load_grasses():
    with Image.open(ASSETS / "growth-grasses.png") as image:
        width, height = image.width // 3, image.height // 2
        clumps = []
        for index in range(6):
            x, y = index % 3 * width, index // 3 * height
            cell = image.crop((x, y, x + width, y + height)).convert("RGBA")
            alpha = cell.getchannel("A").point(lambda value: 255 if value >= 26 else 0)
            bounds = alpha.getbbox()
            if bounds is None:
                raise ValueError(f"Missing grass clump {index + 1}")
            clump = cell.crop(bounds)
            clump.putalpha(clump.getchannel("A").point(lambda value: value if value >= 14 else 0))
            clumps.append(ImageOps.mirror(clump) if index % 2 else clump)
    return clumps


def grow(plate, clump, x, y, height, breadth):
    if height < 3:
        return
    width = max(1, round(clump.width * height / clump.height * breadth))
    plant = clump.resize((width, height), Image.Resampling.LANCZOS)
    plate.alpha_composite(plant, (x - width // 2, y - height))


def field_timelapse(day):
    withered = beds_only(day, "growth-withered.png")
    wild_beds = beds_only(day, "field-overgrown.png")
    clumps = load_grasses()
    waiting = []
    neglected = []
    for frame in range(FRAME_COUNT):
        wait_plate = Image.blend(day, withered, ease(frame, 1, 7))
        late_plate = Image.blend(withered, wild_beds, ease(frame, 1, WEEDS_MATURE_FRAME))
        for plant, x, y, sprout, mature, breadth, delay in PATCHES:
            first_growth = ease(frame, 4 + delay, 11 + delay)
            second_growth = ease(frame, delay, WEEDS_MATURE_FRAME - 3 + delay)
            grow(wait_plate, clumps[plant], x, y, round(sprout * first_growth), breadth)
            height = round(sprout + (mature - sprout) * second_growth)
            grow(late_plate, clumps[plant], x, y, height, breadth)
        waiting.append(wait_plate)
        neglected.append(late_plate)
    return waiting, neglected


@lru_cache(maxsize=1)
def night_sky(size):
    night = load_rgba("night-field.png", size)
    mask = Image.new("L", size)
    # Keep the same root positions, figure, and changing crops below the horizon.
    ImageDraw.Draw(mask).polygon(
        [(0, 0), (size[0], 0), (size[0], 265), (707, 275), (481, 243),
         (270, 235), (180, 233), (0, 242)],
        fill=255,
    )
    window = Image.new("L", size)
    ImageDraw.Draw(window).ellipse((88, 294, 137, 345), fill=255)
    return night, ImageChops.lighter(
        mask.filter(ImageFilter.GaussianBlur(36)),
        window.filter(ImageFilter.GaussianBlur(8)),
    )


def nightfall(art, frame):
    if frame < 3:
        return art
    dusk = Image.blend(art, Image.new("RGBA", art.size, "#8d574b"), 0.26)
    moonlight = ImageOps.colorize(
        ImageOps.grayscale(art), "#111d32", "#9db5cf", mid="#3b566f", midpoint=160,
    ).convert("RGBA")
    sky, sky_mask = night_sky(art.size)
    night = Image.composite(sky, moonlight, sky_mask)
    twilight = Image.blend(art, dusk, ease(frame, 2, 8))
    return Image.blend(twilight, night, ease(frame, 6, 15))
