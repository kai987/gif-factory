"""Compose the paper-cut rabbit pickup on page three."""

from PIL import Image

from render_sample import ASSETS, FARMER_FOOT, RABBIT_ACTION, RABBIT_GROUND, disturbed_soil, paste_paper
from render_storybook import Sprite, add_shadow, load_atlas, sprites


PICKUP_FOOT = (598, RABBIT_GROUND)
PICKUP_ANCHORS = ((109, 470), (129, 403), (130, 384), (109, 446), (100, 476), (117, 488))
# Match each passing pose's support shoe to the preceding contact pose.
WALK_ANCHORS = (125, 179, 125, 190, 150, 123)
WALK_STEPS = (
    (1, 289, 511), (2, 355, 511), (3, 393, 527), (4, 466, 527),
    (1, 493, 548), (2, 559, 548), (5, 573, RABBIT_GROUND),
)
HOE_BLADE = (367, 501)


def tilted_hoe(hoe):
    # Let the handle swing down around the blade that is already at the soil.
    width, height = hoe.image.size
    pivot = (width, width)
    padded = Image.new("RGBA", (2 * width, 2 * width))
    padded.alpha_composite(hoe.image, (0, width - height))
    turned = padded.rotate(-21, Image.Resampling.BICUBIC, center=pivot)
    box = turned.getbbox()
    return Sprite(turned.crop(box), (pivot[0] - box[0], pivot[1] - box[1]))


def add_resting_rabbit(art, rabbit):
    front = RABBIT_ACTION[-1][1]
    add_shadow(
        art, front - rabbit.image.width // 2, RABBIT_GROUND,
        round(rabbit.image.width * 0.36), 69,
    )
    paste_paper(art, rabbit, front, RABBIT_GROUND)


def pickup_frames(plate, resting_rabbit, hoe, opening):
    farmer = sprites(load_atlas(ASSETS / "pickup-farmer.png"), PICKUP_ANCHORS, 0.47)
    walk_cells = load_atlas(ASSETS / "walk-farmer.png")
    walk_anchors = [(x, cell.height - 1) for x, cell in zip(WALK_ANCHORS, walk_cells, strict=True)]
    walkers = sprites(walk_cells, walk_anchors, 0.44)
    # The work spot is farther back than the foreground where the hoe reappears.
    hoe = sprites([hoe.image], [hoe.anchor], 0.80)[0]

    release = plate.copy()
    add_shadow(release, *FARMER_FOOT, 48, 64)
    paste_paper(release, tilted_hoe(hoe), *HOE_BLADE)
    disturbed_soil(release, plate, False)
    paste_paper(release, walkers[0], *FARMER_FOOT)
    add_resting_rabbit(release, resting_rabbit)
    frames = [opening, release]

    base = plate.copy()
    paste_paper(base, hoe, *HOE_BLADE)
    disturbed_soil(base, plate, False)
    for index, x, y in WALK_STEPS:
        art = base.copy()
        add_shadow(art, x, y, 45, 64)
        paste_paper(art, walkers[index], x, y)
        add_resting_rabbit(art, resting_rabbit)
        frames.append(art)

    for index, pose in enumerate(farmer):
        art = base.copy()
        add_shadow(art, *PICKUP_FOOT, 46, 64)
        paste_paper(art, pose, *PICKUP_FOOT)
        if index < 2:
            add_resting_rabbit(art, resting_rabbit)
        frames.append(art)
    return frames + [frames[-1]] * 3
