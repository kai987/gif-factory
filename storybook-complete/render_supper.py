"""Render the fixed-camera supper illustration for page four."""

from pathlib import Path

from PIL import Image


ASSETS = Path(__file__).resolve().parent / "assets"
ART_SIZE = (1080, 720)
POSE_HOLDS = (3, 2, 2, 3, 3, 5)
TABLE_EDGE = 517


def supper_frames():
    """Return eighteen RGBA frames of the farmer eating a bite of supper."""
    with Image.open(ASSETS / "supper-interior.png") as image:
        room = image.convert("RGBA").resize(ART_SIZE, Image.Resampling.LANCZOS)
    tabletop = room.crop((0, TABLE_EDGE, ART_SIZE[0], ART_SIZE[1]))

    frames = []
    with Image.open(ASSETS / "supper-farmer.png") as atlas:
        width, height = atlas.width // 3, atlas.height // 2
        for index, hold in enumerate(POSE_HOLDS):
            x, y = index % 3 * width, index // 3 * height
            # All cells share one scale and a stable waist baseline behind the table.
            farmer = atlas.crop((x + 50, y + 10, x + 440, y + 490))
            farmer = farmer.resize((296, 365), Image.Resampling.LANCZOS)
            frame = room.copy()
            frame.alpha_composite(farmer, (263, 158))
            frame.paste(tabletop, (0, TABLE_EDGE))
            frames.extend([frame] * hold)
    return frames
