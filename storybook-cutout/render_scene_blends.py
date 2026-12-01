"""Dissolve between indoor and outdoor illustrations without adding frames."""

from PIL import Image


# Incoming opacity and warm paper opacity on the last two and first three frames.
# The paper softens the brief overlap between differently positioned characters.
DISSOLVE = ((0.022, 0.06), (0.096, 0.27), (0.50, 0.48), (0.904, 0.27), (0.978, 0.06))


def blend_scene_boundary(outgoing, incoming):
    """Replace the held poses around a scene change, before captions are drawn."""
    before = outgoing[-1]
    after = incoming[0]
    paper = Image.new("RGBA", before.size, "#e8c897")
    blended = [
        Image.blend(Image.blend(before, after, progress), paper, warmth)
        for progress, warmth in DISSOLVE
    ]
    outgoing[-2:] = blended[:2]
    incoming[:3] = blended[2:]
