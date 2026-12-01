"""Render the cut-paper pilot for page 2 of 守株待兔."""

import argparse
from pathlib import Path
import sys

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageOps


HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets"
sys.path.insert(0, str(HERE.parent / "storybook-complete"))

from render_storybook import (  # noqa: E402
    PAGE_FRAMES, Sprite, add_shadow, encode, load_atlas, load_plate, make_layout,
    paper_frames, sprites,
)


FARMER_SEQUENCE = (5, 0, 1, 2, 2, 3, 4, 5, 0, 1, 2, 2, 3, 4, 5, 0, 1, 2)
FARMER_FOOT = (246, 501)
RABBIT_GROUND = 561
MP4_OPTIONS = ("-c:v", "libx264", "-crf", "17", "-pix_fmt", "yuv420p", "-movflags", "+faststart")
GIF_OPTIONS = (
    "-filter_complex_threads", "1", "-filter_complex",
    "scale=720:-2:flags=lanczos,split[a][b];"
    "[a]palettegen[p];[b][p]paletteuse=dither=bayer:bayer_scale=4",
    "-loop", "-1",
)

# Rabbit pose, forward edge along the path, lift above the path.
RABBIT_ACTION = (
    (0, 117, 0), (0, 136, 0), (1, 196, 12), (1, 259, 24),
    (2, 320, 0), (0, 373, 0), (3, 432, 14), (3, 502, 22),
    (2, 568, 0), (1, 634, 14), (1, 704, 9), (4, 753, 0),
    (5, 735, 0),
)


def paste_paper(art, sprite, x, y):
    # Lift each cut piece slightly from the paper beneath it.
    alpha = ImageOps.expand(sprite.image.getchannel("A"), border=5)
    alpha = alpha.filter(ImageFilter.GaussianBlur(1.8)).point(lambda value: round(value * 0.23))
    shadow = Image.new("RGBA", alpha.size, "#553d2b")
    shadow.putalpha(alpha)
    art.alpha_composite(shadow, (x - sprite.anchor[0] - 3, y - sprite.anchor[1] - 2))
    sprite.paste(art, x, y)


def rigid_blade(downstroke):
    # Reuse the falling tool's blade, whose angle is already fixed to the shaft.
    left, top = (position - anchor for position, anchor in zip(FARMER_FOOT, downstroke.anchor))
    window = (346 - left, 432 - top, 388 - left, 480 - top)
    blade = downstroke.image.crop(window)
    mask = Image.new("L", blade.size)
    ImageDraw.Draw(mask).polygon(
        [(24, 1), (41, 4), (41, 47), (2, 47), (2, 38), (21, 15), (17, 11)],
        fill=255,
    )
    blade.putalpha(ImageChops.multiply(blade.getchannel("A"), mask))
    return blade


def planted_pose(pose, blade, drop):
    left, top = (position - anchor for position, anchor in zip(FARMER_FOOT, pose.anchor))
    art = pose.image.copy()
    remove = ((351, 463), (371, 463), (371, 501), (324, 501),
              (324, 488), (346, 481), (346, 475))
    ImageDraw.Draw(art).polygon([(x - left, y - top) for x, y in remove], fill=(0, 0, 0, 0))
    art.alpha_composite(blade, (329 - left, 432 + drop - top))
    return Sprite(art, pose.anchor)


def disturbed_soil(art, plate, contact):
    box = (323, 481, 378, 510)
    texture = plate.crop(box)
    shadow = Image.new("RGBA", texture.size)
    ImageDraw.Draw(shadow).polygon(
        [(9, 20), (16, 17), (27, 16), (37, 16), (46, 19), (41, 22), (13, 24)],
        fill=(95, 59, 32, 135),
    )
    art.alpha_composite(shadow, box[:2])
    lip = Image.new("L", texture.size)
    draw = ImageDraw.Draw(lip)
    draw.polygon(
        [(8, 22), (17, 19), (22, 20), (28, 17), (33, 19), (42, 17),
         (48, 20), (45, 24), (22, 25), (15, 24)],
        fill=255,
    )
    if contact:
        draw.polygon([(5, 13), (10, 10), (14, 12), (12, 16), (8, 17)], fill=255)
        draw.polygon([(38, 5), (43, 3), (46, 7), (44, 10), (40, 9)], fill=255)
    else:
        draw.polygon([(5, 20), (10, 17), (14, 19), (12, 23), (8, 24)], fill=255)
        draw.polygon([(46, 16), (51, 13), (54, 16), (50, 20)], fill=255)
    art.paste(ImageEnhance.Brightness(texture).enhance(1.12), box[:2], lip)


def working_art(plate):
    farmer_cells = load_atlas(ASSETS / "farmer.png")
    farmer = sprites(
        farmer_cells,
        ((108, 442), (106, 470), (120, 485), (113, 472), (122, 434), (118, 454)),
        0.47,
    )
    blade = rigid_blade(farmer[3])
    farmer[4] = planted_pose(farmer[4], blade, 30)
    farmer[5] = planted_pose(farmer[5], blade, 32)
    poses = []
    for index, pose in enumerate(farmer):
        art = plate.copy()
        add_shadow(art, *FARMER_FOOT, 48, 64)
        paste_paper(art, pose, *FARMER_FOOT)
        if index in (4, 5):
            disturbed_soil(art, plate, index == 4)
        poses.append(art)
    return poses


def rabbit_poses():
    rabbit_cells = load_atlas(ASSETS / "rabbit.png")
    return sprites(
        rabbit_cells,
        [(cell.width, cell.height) for cell in rabbit_cells],
        0.30,
    )


def make_art(rabbit_action=RABBIT_ACTION, farmer_sequence=FARMER_SEQUENCE, plate=None):
    if plate is None:
        plate = load_plate(ASSETS / "field.png")
    working = working_art(plate)
    rabbit = rabbit_poses()
    rabbit_sequence = rabbit_action + (rabbit_action[-1],) * (PAGE_FRAMES - len(rabbit_action))
    for farmer_pose, (rabbit_pose, front, lift) in zip(farmer_sequence, rabbit_sequence, strict=True):
        art = working[farmer_pose].copy()
        pose = rabbit[rabbit_pose]
        add_shadow(
            art, front - pose.image.width // 2, RABBIT_GROUND,
            round(pose.image.width * 0.36), 69 - lift,
        )
        paste_paper(art, pose, front, RABBIT_GROUND - lift)
        yield art


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--font", default="/System/Library/Fonts/Supplemental/Songti.ttc")
    parser.add_argument("--font-index", default=6, type=int)
    args = parser.parse_args()
    paper = make_layout(args.font, args.font_index)[1]
    frames = list(paper_frames(paper, list(make_art())))
    encode(frames, MP4_OPTIONS, HERE / "page-02.mp4")
    encode(frames, GIF_OPTIONS, HERE / "page-02.gif")


if __name__ == "__main__":
    main()
