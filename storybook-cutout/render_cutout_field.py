"""Animate the cardstock field while preserving the approved stage geometry."""

from functools import lru_cache

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

from render_sample import ASSETS, PAGE_FRAMES, load_atlas, load_plate, sprites
from render_celestial import clean_night
from render_field_time import ease


# Species, fixed root x/y, mature height, mirror, growth delay.
GRASS_PATCHES = (
    (0, 45, 442, 149, False, 0),
    (1, 145, 434, 166, True, 2),
    (0, 237, 448, 197, False, 1),
    (1, 350, 438, 166, False, 2),
    (0, 465, 441, 187, True, 1),
    (1, 576, 442, 185, True, 0),
    (1, 669, 449, 133, False, 3),
    (1, 64, 490, 223, False, 1),
    (0, 150, 481, 250, True, 0),
    (1, 253, 498, 263, True, 1),
    (0, 362, 490, 222, False, 3),
    (1, 448, 502, 273, False, 0),
    (0, 553, 498, 306, True, 2),
    (1, 657, 492, 207, True, 1),
)
# One lighting cycle across both pages, with the night held across the cut.
WAITING_LIGHT = (0, 0, 0, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 15)
DAWN_LIGHT = (WAITING_LIGHT[-1], 15, 15, 15, 14, 13, 12, 11, 10, 9, 8, 7, 6, 5, 4, 3, 0, 0)


def field_props():
    grasses = [load_atlas(ASSETS / "grass-leafy-a.png"), leafy_sedge()]
    hoe_cell = load_atlas(ASSETS / "field-props.png")[5]
    hoe = sprites([hoe_cell], [(hoe_cell.width, hoe_cell.height)], 0.39)[0]
    return grasses, hoe


def leafy_sedge():
    # Keep the clean plant area below the stray alpha at the top of the sheet.
    with Image.open(ASSETS / "grass-leafy-b.png") as atlas:
        width, height = atlas.width // 3, atlas.height // 2
        cells = []
        for index, margin in enumerate((389, 287, 214, 0, 0, 0)):
            x, y = index % 3 * width, index // 3 * height
            cell = atlas.crop((x, y + margin, x + width, y + height)).convert("RGBA")
            alpha = cell.getchannel("A").point(lambda value: 255 if value >= 28 else 0)
            cells.append(cell.crop(alpha.getbbox()))
        return cells


def wilted_beds(day):
    edit = load_plate(ASSETS / "field-wilted.png")
    mask = Image.new("L", day.size)
    ImageDraw.Draw(mask).polygon(
        [(0, 421), (370, 419), (726, 418), (740, 451), (729, 487),
         (694, 502), (405, 510), (0, 505)],
        fill=255,
    )
    return Image.composite(edit, day, mask.filter(ImageFilter.GaussianBlur(8)))


def rooted_stages(cells, height, mirror):
    if mirror:
        cells = [ImageOps.mirror(cell) for cell in cells]
    anchors = []
    for cell in cells:
        alpha = cell.getchannel("A")
        roots = alpha.crop((0, max(0, cell.height - 14), cell.width, cell.height))
        left, _, right, _ = roots.point(lambda value: 255 if value >= 28 else 0).getbbox()
        anchors.append(((left + right) // 2, cell.height))
    # A clump keeps its scale as its leaf and stem drawings change.
    poses = sprites(cells, anchors, height / cells[-1].height)
    left = max(pose.anchor[0] for pose in poses)
    right = max(pose.image.width - pose.anchor[0] for pose in poses)
    heights = [pose.image.height for pose in poses]
    bottom = max(heights)
    frames = []
    for pose in poses:
        frame = Image.new("RGBA", (left + right, bottom))
        pose.paste(frame, left, bottom)
        frames.append(frame.convert("RGBa"))
    return frames, heights, (left, bottom)


def grow_clump(canvas, frames, heights, origin, progress):
    position = progress * (len(frames) - 1)
    index = int(position)
    weight = position - index
    if weight == 0:
        image = frames[index].convert("RGBA")
    else:
        image = Image.blend(frames[index], frames[index + 1], weight).convert("RGBA")
        # Expose the extending tips at their new height while retaining blade width.
        limit = heights[index] + weight * (heights[index + 1] - heights[index])
        feather = Image.new("L", (1, image.height))
        feather.putdata([
            round(255 * max(0, min(1, (row - image.height + limit + 8) / 8)))
            for row in range(image.height)
        ])
        matte = feather.resize(image.size, Image.Resampling.NEAREST)
        image.putalpha(ImageChops.multiply(image.getchannel("A"), matte))
    canvas.alpha_composite(image, origin)


def field_timelapse(day, grasses):
    wilted = wilted_beds(day)
    patches = [
        (rooted_stages(grasses[index], height, mirror), x, y, delay)
        for index, x, y, height, mirror, delay in GRASS_PATCHES
    ]
    waiting = []
    neglected = []
    for frame in range(PAGE_FRAMES):
        wait = Image.blend(day, wilted, ease(frame, 1, 8))
        sprouts = Image.new("RGBA", day.size)
        weeds = Image.new("RGBA", day.size)
        for (stages, heights, (left, bottom)), x, y, delay in patches:
            new_growth = ease(frame, 4 + delay, 11 + delay)
            full_growth = ease(frame, delay, 12 + delay)
            origin = (x - left, y - bottom)
            sprout = stages[0].convert("RGBA")
            sprout.putalpha(sprout.getchannel("A").point(lambda value: round(value * new_growth)))
            sprouts.alpha_composite(sprout, origin)
            grow_clump(weeds, stages, heights, origin, full_growth)
        waiting.append((wait, sprouts))
        neglected.append((wilted, weeds))
    return waiting, neglected


@lru_cache(maxsize=1)
def night_sky(size):
    plate = clean_night(load_plate(ASSETS / "field-night.png"))
    sky = Image.new("L", size)
    ImageDraw.Draw(sky).polygon(
        [(0, 0), (size[0], 0), (size[0], 269), (690, 280), (491, 251),
         (332, 264), (225, 228), (0, 244)],
        fill=255,
    )
    window = Image.new("L", size)
    ImageDraw.Draw(window).ellipse((82, 321, 143, 369), fill=255)
    mask = ImageChops.lighter(
        sky.filter(ImageFilter.GaussianBlur(28)),
        window.filter(ImageFilter.GaussianBlur(7)),
    )
    return plate, mask


def nightfall(art, frame, weeds):
    if frame < 3:
        return art
    dusk = Image.blend(art, Image.new("RGBA", art.size, "#885748"), 0.25)
    red, green, blue = art.convert("RGB").split()
    moonlight = Image.merge("RGB", (
        red.point(lambda value: round(11 + 0.31 * value)),
        green.point(lambda value: round(22 + 0.36 * value)),
        blue.point(lambda value: round(49 + 0.41 * value)),
    )).convert("RGBA")
    plate, mask = night_sky(art.size)
    mask = ImageChops.multiply(mask, ImageOps.invert(weeds))
    night = Image.composite(plate, moonlight, mask)
    twilight = Image.blend(art, dusk, ease(frame, 2, 8))
    return Image.blend(twilight, night, ease(frame, 6, 15))
