from pathlib import Path
import sys

from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from render_book import BOOK_CAPTIONS
from render_storybook import ART_ORIGIN, ART_SIZE, FPS, PAGE_FRAMES, PAGE_SIZE

BOOK_TITLE = "守株待兔"
TITLE_ORIGIN = (28, 38)
CAPTION_ORIGIN = (28, 918)
EXPANDED_TOP = 76

def make_paper(font_path):
    texts = [caption for _, caption in BOOK_CAPTIONS]
    with TTFont(font_path) as font:
        missing = set(map(ord, BOOK_TITLE + "".join(texts))) - font.getBestCmap().keys()
        assert not missing, "".join(map(chr, sorted(missing)))

    width, height = PAGE_SIZE
    expanded_height = ART_SIZE[1] * width // ART_SIZE[0]
    assert expanded_height * ART_SIZE[0] == ART_SIZE[1] * width
    title_font = ImageFont.truetype(font_path, 46)
    caption_font = ImageFont.truetype(font_path, 36)
    papers = []
    for text in texts:
        paper = Image.new("RGB", PAGE_SIZE, "#f9f1e1")
        draw = ImageDraw.Draw(paper)
        title_box = draw.textbbox(TITLE_ORIGIN, BOOK_TITLE, font=title_font, anchor="lm")
        caption_box = draw.textbbox(CAPTION_ORIGIN, text, font=caption_font, anchor="lm")
        assert 0 <= title_box[1] < title_box[3] < EXPANDED_TOP
        assert EXPANDED_TOP + expanded_height < caption_box[1] < caption_box[3] <= height
        assert 0 <= caption_box[0] < caption_box[2] <= width
        draw.text(TITLE_ORIGIN, BOOK_TITLE, font=title_font, fill="#6a553d", anchor="lm")
        draw.text(CAPTION_ORIGIN, text, font=caption_font, fill="#514133", anchor="lm")
        papers.append(paper)
    return papers, (width, expanded_height)
