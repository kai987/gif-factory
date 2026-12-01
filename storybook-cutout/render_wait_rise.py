"""Cut-paper farmer poses shared by the waiting, time-lapse and ending pages."""

from functools import lru_cache

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

from render_sample import ASSETS, load_atlas, sprites
from render_storybook import Sprite, expose


FACE_CROP = (180, 210)
SLEEP_EYES = ((53, 120, 72, 144), (79, 119, 100, 144))
RISING_MOUTHS = ((72, 109, 107, 137), (7, 116, 45, 143), (7, 109, 42, 138), (22, 107, 59, 135))
KNEEL_ANCHORS = (116, 112, 112, 125, 150)


@lru_cache(maxsize=3)
def face_inlay(asset, regions, scale):
    """Register each local facial edit to the original atlas crop."""
    size = tuple(round(length * scale) for length in FACE_CROP)
    with Image.open(ASSETS / asset) as image:
        patch = image.convert("RGBA").resize(size, Image.Resampling.LANCZOS)
    matte = Image.new("L", FACE_CROP)
    draw = ImageDraw.Draw(matte)
    for region in regions:
        draw.rectangle(region, fill=255)
    matte = matte.filter(ImageFilter.GaussianBlur(1.4)).resize(size, Image.Resampling.LANCZOS)
    return patch, matte


def add_face_inlay(image, asset, regions, amount=1.0, scale=1.0):
    patch, matte = face_inlay(asset, regions, scale)
    source = image.crop((0, 0, *patch.size))
    matte = ImageChops.multiply(matte, source.getchannel("A"))
    matte = matte.point(lambda alpha: round(alpha * amount))
    edited = image.copy()
    edited.paste(patch, (0, 0), matte)
    return edited


def left_facing_cells(asset):
    return [ImageOps.mirror(cell) for cell in load_atlas(ASSETS / asset)]


def bend_feature(image, box, amount, displacement):
    left, top, right, bottom = box
    width, height = right - left, bottom - top
    columns = [*range(0, width, 3), width]
    rows = [*range(0, height, 3), height]

    def source(x, y):
        feather = min(1, x / 5, (width - x) / 5, y / 8, (height - y) / 8)
        return x, y - amount * feather * displacement(x)

    mesh = [
        ((x0, y0, x1, y1), (*source(x0, y0), *source(x0, y1), *source(x1, y1), *source(x1, y0)))
        for y0, y1 in zip(rows, rows[1:])
        for x0, x1 in zip(columns, columns[1:])
    ]
    paper = image.crop(box)
    bent = paper.transform(paper.size, Image.Transform.MESH, mesh, Image.Resampling.BICUBIC)
    edited = image.copy()
    edited.paste(bent, (left, top))
    return edited


def turn_mouth_down(image, box, amount):
    width = box[2] - box[0]

    def displacement(x):
        arc = max(-1, min(1, (x - width / 2) / (width / 3)))
        return 12 * arc ** 2 + 2.3 * arc - 6

    return bend_feature(image, box, amount, displacement)


def waiting_poses():
    cells = left_facing_cells("wait-atlas.png")
    # Keep the hopeful face and cross-legged base as the hand moves.
    poses = sprites(cells, [(166, 451)] * len(cells), 0.37)
    return expose([(pose, 55) for pose in poses], (3, 2, 2, 2, 3, 6))


def resting_pose(seated, amount):
    """Close the eyes without moving the seated silhouette or its anchor."""
    if amount <= 0:
        return seated
    eyes_closed = add_face_inlay(seated.image, "face-sleep.png", SLEEP_EYES, min(1.0, amount), 0.37)
    return Sprite(eyes_closed, seated.anchor)


def rising_poses(seated):
    cells = left_facing_cells("rise-atlas.png")[1:5]
    shoe_anchors = (111, 120, 123, 104)
    # Let the smile soften while he rises, then give the standing pose a distinct beat.
    rising = [
        turn_mouth_down(cell, box, amount)
        for cell, box, amount in zip(cells, RISING_MOUTHS, (0.10, 0.25, 0.40, 0.56), strict=True)
    ]
    kneeling = left_facing_cells("kneel-atlas.png")[1:]
    kneeling[-1] = turn_mouth_down(kneeling[-1], (45, 153, 76, 183), 1.0)
    action = [*rising, *kneeling]
    # Keep the lead shoe and then the grounded knees registered to the same soil.
    anchors = [
        (x, cell.height - 1)
        for x, cell in zip((*shoe_anchors, *KNEEL_ANCHORS), action, strict=True)
    ]
    poses = [seated, *sprites(action, anchors, 0.448)]
    shadows = (55, 48, 45, 43, 40, 44, 49, 54, 54, 54)
    return expose(list(zip(poses, shadows, strict=True)), (2, 2, 2, 2, 2, 1, 1, 1, 1, 4))
