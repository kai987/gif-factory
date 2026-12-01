"""Export the seven cut-paper pages of 守株待兔 as a continuous film and individual GIFs."""

import argparse
from itertools import chain
from pathlib import Path

from PIL import ImageChops

from render_sample import (
    ASSETS, GIF_OPTIONS, HERE, MP4_OPTIONS, add_shadow, encode, load_plate, make_art,
    make_layout, paper_frames, paste_paper, rabbit_poses, working_art,
)
from render_celestial import clean_day, moving_sky
from render_cutout_field import DAWN_LIGHT, WAITING_LIGHT, field_props, field_timelapse, nightfall
from render_cutout_supper import supper_frames
from render_farmer_accents import hoeing_accents
from render_field_time import ease
from render_memory_bubble import memory_bubble
from render_pickup import pickup_frames
from render_scene_blends import blend_scene_boundary
from render_season import falling_leaf_layer, seasonal_background, seasonal_scene
from render_storybook import FPS
from render_wait_rise import resting_pose, rising_poses, waiting_poses
from story import BOOK_CAPTIONS


OUTPUT = HERE / "output-kaiti"
TITLE_FONT = Path.home() / "Library/Fonts/STKAITI.TTF"
FARMER_AT_STUMP = (708, 561)
HOE_AT_STUMP = (820, 579)
WAITING_CLOUD_TICK = 52

# The first running frame is still out of view.
RABBIT_ENTRANCE = (
    (0, -12, 0), (1, 43, 8), (1, 103, 19), (2, 170, 0),
    (0, 231, 0), (3, 296, 15), (3, 360, 23), (2, 425, 0),
    (0, 493, 0), (1, 570, 12), (1, 654, 11), (3, 720, 6),
    (4, 753, 0), (5, 735, 0),
)
HOE_STROKES = (5, 0, 1, 2, 3, 4) * 3
IMPACT_FRAME = 12
COLLISION_STROKES = HOE_STROKES[:IMPACT_FRAME] + (5,) * 6
COLLISION_REACTION = (0.0,) * IMPACT_FRAME + (0.72, 1.0, 1.0, 1.0, 1.0, 1.0)


def stump_scene(plate, weeds, pose, shadow_radius, hoe, tick):
    art, foliage = seasonal_background(plate, tick)
    art.alpha_composite(weeds)
    paste_paper(art, hoe, *HOE_AT_STUMP)
    add_shadow(art, *FARMER_AT_STUMP, shadow_radius, 64)
    paste_paper(art, pose, *FARMER_AT_STUMP)
    leaves = falling_leaf_layer(art.size, tick)
    art.alpha_composite(leaves)
    shield = ImageChops.lighter(foliage, weeds.getchannel("A"))
    return art, ImageChops.lighter(shield, leaves.getchannel("A"))


def waiting_scene(plate, weeds, pose, shadow, hoe, light, tick):
    pose = resting_pose(pose, ease(light, 10, 15))
    art, shield = stump_scene(plate, weeds, pose, shadow, hoe, tick)
    art = nightfall(art, light, shield)
    return moving_sky(art, tick, WAITING_CLOUD_TICK + tick, light)


def daylight_scene(art, cloud_tick, season_tick=0, sky_tick=-1):
    art = seasonal_scene(art, season_tick)[0]
    return moving_sky(art, sky_tick, cloud_tick, 0)


def make_pages():
    field = clean_day(load_plate(ASSETS / "field.png"))
    grasses, hoe = field_props()
    working = working_art(field)
    work_sequence = HOE_STROKES[1:] + HOE_STROKES[:1]
    hoeing = [
        daylight_scene(hoeing_accents(working[pose], pose, index), index)
        for index, pose in enumerate(work_sequence)
    ]
    bump_start = len(hoeing) - 1
    bump = [
        hoeing_accents(art, pose, bump_start + index, shock=shock)
        for index, (art, pose, shock) in enumerate(
            zip(
                make_art(RABBIT_ENTRANCE, COLLISION_STROKES, field),
                COLLISION_STROKES, COLLISION_REACTION, strict=True,
            )
        )
    ]
    pick_up = pickup_frames(field, rabbit_poses()[-1], hoe, bump[-1])
    pickup_start = bump_start + len(bump) - 1
    bump = [daylight_scene(art, bump_start + index) for index, art in enumerate(bump)]
    pick_up = [daylight_scene(art, pickup_start + index) for index, art in enumerate(pick_up)]

    waiting_fields, growing_fields = field_timelapse(field, grasses)
    waiting = waiting_poses()
    seated, seated_shadow = waiting[-1]
    wait = [
        memory_bubble(waiting_scene(plate, weeds, pose, shadow, hoe, light, index), bump, index, light)
        for index, ((plate, weeds), (pose, shadow), light) in enumerate(
            zip(waiting_fields, waiting, WAITING_LIGHT, strict=True)
        )
    ]
    dawn_start = len(wait) - 1
    time_lapse = [
        memory_bubble(
            waiting_scene(plate, weeds, seated, seated_shadow, hoe, light, dawn_start + index),
            bump, dawn_start + index, light,
        )
        for index, ((plate, weeds), light) in enumerate(zip(growing_fields, DAWN_LIGHT, strict=True))
    ]
    regret_start = dawn_start + len(time_lapse) - 1
    ending_poses = rising_poses(seated)
    hold_start = len(ending_poses) - FPS // 2
    mature_field, mature_weeds = growing_fields[-1]
    regret = []
    for index, (pose, shadow) in enumerate(ending_poses[:hold_start + 1]):
        tick = regret_start + index
        art, _ = stump_scene(mature_field, mature_weeds, pose, shadow, hoe, tick)
        regret.append(moving_sky(art, tick, WAITING_CLOUD_TICK + tick, 0))
    regret.extend([regret[-1]] * (len(ending_poses) - len(regret)))
    supper = supper_frames()
    blend_scene_boundary(pick_up, supper)
    blend_scene_boundary(supper, wait)
    return hoeing, bump, pick_up, supper, wait, time_lapse, regret


def book_layout(font_path, font_index):
    return make_layout(
        font_path, font_index, BOOK_CAPTIONS, title_font=(TITLE_FONT, 0),
        caption_size=36, show_page_numbers=False,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--font", default=str(TITLE_FONT))
    parser.add_argument("--font-index", default=0, type=int)
    args = parser.parse_args()
    OUTPUT.mkdir(exist_ok=True)
    layout = book_layout(args.font, args.font_index)
    pages = [
        list(paper_frames(paper, art))
        for paper, art in zip(layout, make_pages(), strict=True)
    ]
    for index, page in enumerate(pages, 1):
        encode(page, GIF_OPTIONS, OUTPUT / f"page-{index:02}.gif")
    encode(chain.from_iterable(pages), MP4_OPTIONS, OUTPUT / "shou-zhu-dai-tu.mp4")


if __name__ == "__main__":
    main()
