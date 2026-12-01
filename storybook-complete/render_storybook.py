"""Compose the pages of 守株待兔, their GIFs, and the complete flipbook."""

import argparse
from dataclasses import dataclass
from pathlib import Path
import runpy
import subprocess

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

from render_field_time import field_timelapse, nightfall
from render_supper import supper_frames
from render_turn import turn_frames


HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets"
SAMPLE = HERE.parent / "storybook-demo"
OUTPUT = HERE / "output-seven"
FPS = 6
PAGE_FRAMES = 18
PAGE_SIZE = (1200, 960)
ART_SIZE = (1080, 720)
ART_ORIGIN = (60, 90)
CAPTIONS = (
    ("农夫挥锄", "从前，有个农夫每天在田里挥锄。"),
    ("兔撞树桩", "一只兔子飞奔而来，一头撞上了树桩。"),
    ("农夫捡兔", "农夫弯下腰，把兔子抱了起来。"),
    ("回家饱餐", "农夫把兔子带回家，美美地饱餐了一顿。"),
    ("守着树桩", "他搁下锄头，从白天等到天黑。"),
    ("昼夜交替", "田里的荒草一寸寸长高。"),
    ("起身垂头", "望着满田荒草，农夫站起身，垂下了头。"),
)


@dataclass(frozen=True)
class Sprite:
    image: Image.Image
    anchor: tuple[int, int]

    def paste(self, canvas, x, y):
        canvas.alpha_composite(self.image, (x - self.anchor[0], y - self.anchor[1]))


def load_plate(path):
    with Image.open(path) as plate:
        return plate.convert("RGBA").resize(ART_SIZE, Image.Resampling.LANCZOS)


def load_atlas(filename):
    with Image.open(ASSETS / filename) as atlas:
        width, height = atlas.width // 3, atlas.height // 2
        cells = []
        for index in range(6):
            x = index % 3 * width
            split = 500 if filename == "farmer-lift.png" and index % 3 == 2 else height
            top, bottom = (0, split) if index < 3 else (split, atlas.height)
            cell = atlas.crop((x, top, x + width, bottom)).convert("RGBA")
            bounds = cell.getchannel("A").point(lambda alpha: 255 if alpha >= 28 else 0).getbbox()
            if bounds is None:
                raise ValueError(f"Missing pose {index + 1} in {filename}")
            cells.append(cell.crop(bounds))
        return cells


def sprites(cells, anchors, scale):
    return [
        Sprite(
            cell.resize(
                (round(cell.width * scale), round(cell.height * scale)),
                Image.Resampling.LANCZOS,
            ),
            (round(x * scale), round(y * scale)),
        )
        for cell, (x, y) in zip(cells, anchors, strict=True)
    ]


def add_shadow(art, x, y, radius, opacity=72):
    # Small local matte keeps the blur confined to the ground under the sprite.
    shadow = Image.new("RGBA", (radius * 2 + 24, 34))
    ImageDraw.Draw(shadow).ellipse((12, 12, radius * 2 + 11, 22), fill=(92, 58, 35, opacity))
    art.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(4)), (x - radius - 12, y - 17))


def compose_pose(plate, pose, x, y, radius):
    art = plate.copy()
    add_shadow(art, x, y, radius)
    pose.paste(art, x, y)
    return art


def add_rabbit(art, rabbit, front, ground, lift):
    center = front - rabbit.width // 2
    add_shadow(art, center, ground, round(rabbit.width * 0.36), 78 - lift)
    art.alpha_composite(rabbit, (front - rabbit.width, ground - lift - rabbit.height))


def closing_frames(plate, seated):
    cells = [ImageOps.mirror(cell) for cell in load_atlas("farmer-rise.png")[1:]]
    # Hold the lead shoe on the same patch of dirt as the body rises.
    anchors = [(x, cell.height - 1) for x, cell in zip((97, 143, 134, 91, 137), cells, strict=True)]
    rising = sprites(cells, anchors, 0.43)
    poses = [
        compose_pose(plate, pose, 709, 535, shadow_radius)
        for pose, shadow_radius in zip([seated, *rising], (58, 50, 46, 42, 39, 39), strict=True)
    ]
    return expose(poses, (3, 2, 2, 2, 3, 6))


def make_artwork():
    field = load_plate(SAMPLE / "assets" / "field.png")
    demo = runpy.run_path(str(SAMPLE / "render_page.py"))
    rabbit = demo["load_poses"]()
    rabbit_ground = demo["GROUND_Y"]

    working = sprites(
        load_atlas("farmer-hoe.png"),
        ((121, 429), (111, 463), (116, 487), (126, 470), (120, 429), (123, 454)),
        0.47,
    )
    field_work = [compose_pose(field, pose, 230, 487, 49) for pose in working]
    hoeing = expose(field_work, (3, 2, 2, 2, 3, 6))

    bump = []
    rabbit_action = demo["ACTION"]
    rabbit_timeline = rabbit_action + [rabbit_action[-1]] * (PAGE_FRAMES - len(rabbit_action))
    hoe_timeline = (5, 0, 1, 2, 2, 3, 4, 5, 5, 0, 1, 1, 2, 2, 3, 4, 5, 5)
    for hoe_index, (index, front, lift) in zip(hoe_timeline, rabbit_timeline, strict=True):
        art = field_work[hoe_index].copy()
        add_rabbit(art, rabbit[index], front, rabbit_ground, lift)
        bump.append(art)

    lifting = sprites(
        load_atlas("farmer-lift.png"),
        ((114, 472), (114, 409), (125, 378), (121, 450), (113, 488), (109, 503)),
        0.47,
    )
    loose_hoe = load_atlas("farmer-putdown.png")[5].rotate(
        3, resample=Image.Resampling.BICUBIC, expand=True,
    )
    loose_hoe = loose_hoe.crop(loose_hoe.getbbox())
    hoe = sprites([loose_hoe], [(loose_hoe.width, loose_hoe.height)], 0.40)[0]
    work_site = field.copy()
    hoe.paste(work_site, 344, 490)
    pick_up = []
    for index, pose in enumerate(lifting):
        art = work_site.copy()
        add_shadow(art, 615, rabbit_ground, 44)
        if index < 2:
            add_rabbit(art, rabbit[-1], 728, rabbit_ground, 0)
        pose.paste(art, 615, rabbit_ground)
        pick_up.append(art)
    pick_up = expose(pick_up, (3, 3, 2, 2, 2, 6))

    sitting_cells = [ImageOps.mirror(cell) for cell in load_atlas("farmer-sit.png")]
    waiting = sprites(sitting_cells, [(145, cell.height - 1) for cell in sitting_cells], 0.38)
    waiting_field, neglected_field = field_timelapse(field)
    waiting_poses = expose(waiting, (3, 2, 2, 2, 3, 6))
    wait = []
    for index, (plate, pose) in enumerate(zip(waiting_field, waiting_poses, strict=True)):
        hoe.paste(plate, 801, 556)
        art = compose_pose(plate, pose, 709, 535, 58)
        wait.append(nightfall(art, index))

    # Sample the same day-to-night lighting forward, then back toward daylight.
    light_cycle = (0, 0, 4, 7, 10, 12, 15, 15, 15, 15, 13, 11, 9, 6, 3, 0, 0, 0)
    time_lapse = []
    for plate, light_frame in zip(neglected_field, light_cycle, strict=True):
        hoe.paste(plate, 801, 556)
        art = compose_pose(plate, waiting[-1], 709, 535, 58)
        time_lapse.append(nightfall(art, light_frame))

    regret = closing_frames(neglected_field[-1], waiting[-1])
    return (hoeing, bump, pick_up, supper_frames(), wait, time_lapse, regret)


def make_layout(
    font_path, font_index, captions=CAPTIONS, *, title_font=None, caption_size=34,
    show_page_numbers=True,
):
    title_path, title_index = title_font or (font_path, font_index)
    header_font = ImageFont.truetype(title_path, 26, index=title_index)
    page_title_font = ImageFont.truetype(title_path, 46, index=title_index)
    caption_font = ImageFont.truetype(font_path, caption_size, index=font_index)
    number_font = ImageFont.truetype(font_path, 25, index=font_index) if show_page_numbers else None
    pages = []
    for index, (title, caption) in enumerate(captions, 1):
        paper = Image.new("RGBA", PAGE_SIZE, "#f9f1e1")
        draw = ImageDraw.Draw(paper)
        draw.text((60, 48), "守株待兔", font=header_font, fill="#6a553d", anchor="lm")
        if number_font is not None:
            draw.text((1140, 48), f"{index:02} / {len(captions):02}", font=number_font, fill="#6a553d", anchor="rm")
        draw.text((60, 857), title, font=page_title_font, fill="#3d3022", anchor="lm")
        draw.text((62, 912), caption, font=caption_font, fill="#514133", anchor="lm")
        pages.append(paper)
    return pages


def expose(artworks, holds):
    return [art for art, hold in zip(artworks, holds, strict=True) for _ in range(hold)]


def paper_frames(paper, artworks):
    if len(artworks) != PAGE_FRAMES:
        raise ValueError(f"Expected {PAGE_FRAMES} frames, got {len(artworks)}")
    composed = {}
    for art in artworks:
        key = id(art)
        if key not in composed:
            page = paper.copy()
            page.alpha_composite(art, ART_ORIGIN)
            composed[key] = page
        yield composed[key]


def encode(frames, options, destination):
    command = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-f", "rawvideo", "-pixel_format", "rgb24", "-video_size", "1200x960",
        "-framerate", str(FPS), "-i", "pipe:0", *options, str(destination),
    ]
    with subprocess.Popen(command, stdin=subprocess.PIPE) as process:
        for frame in frames:
            process.stdin.write(frame.convert("RGB").tobytes())
        process.stdin.close()
        if process.wait():
            raise subprocess.CalledProcessError(process.returncode, command)


def combine(pages):
    for index, page in enumerate(pages):
        if index:
            yield from turn_frames(pages[index - 1][-1], page[0])
        yield from page


def export_book(artwork, layout):
    OUTPUT.mkdir(exist_ok=True)
    pages = [
        list(paper_frames(paper, frames))
        for paper, frames in zip(layout, artwork, strict=True)
    ]
    gif = [
        "-filter_complex_threads", "1", "-filter_complex",
        "scale=720:-2:flags=lanczos,split[a][b];"
        "[a]palettegen[p];[b][p]paletteuse=dither=bayer:bayer_scale=4",
        "-loop", "-1",
    ]
    for index, page in enumerate(pages, 1):
        encode(page, gif, OUTPUT / f"page-{index:02}.gif")
    mp4 = [
        "-c:v", "libx264", "-crf", "17", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",
    ]
    encode(combine(pages), mp4, OUTPUT / "shou-zhu-dai-tu.mp4")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--font", default="/System/Library/Fonts/Supplemental/Songti.ttc")
    parser.add_argument("--font-index", default=6, type=int)
    args = parser.parse_args()
    export_book(make_artwork(), make_layout(args.font, args.font_index))


if __name__ == "__main__":
    main()
