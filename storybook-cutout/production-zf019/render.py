import argparse
from collections import Counter
from dataclasses import asdict, dataclass
from itertools import chain
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import wave

import numpy as np
from PIL import Image

from layout import (
    ART_ORIGIN, ART_SIZE, BOOK_CAPTIONS, BOOK_TITLE, EXPANDED_TOP, FPS, PAGE_FRAMES, PAGE_SIZE, make_paper,
)

from render_book import make_pages
from verify import FILM, verify
from render_sample import MP4_OPTIONS, encode, paper_frames
from story import TRANSCRIPT_PREFIX

HERE = Path(__file__).resolve().parent
SAMPLE_RATE = 48000
SAMPLES_PER_FRAME = SAMPLE_RATE // FPS
VOICE_LEAD = round(0.12 * SAMPLE_RATE)

@dataclass
class Page:
    number: int
    text: str
    start_frame: int
    end_frame: int
    speech_start_sample: int
    speech_end_sample: int
    original_frames: list[int]


def page_frames(number, count, motion_end):
    # Keep the approved dissolves contiguous across the two scene changes.
    opening = 3 if number in (4, 5) else 0
    closing = 2 if number in (3, 4) else 1
    last_pose = PAGE_FRAMES - closing - 1
    motion_source = list(range(opening, last_pose + 1))
    motion_length = min(count - closing, max(opening + len(motion_source), motion_end))
    motion_length -= opening
    assert motion_length >= len(motion_source)
    # Repeat individual poses in order, without interpolating or dropping art.
    stretched = [
        motion_source[(2 * frame + 1) * len(motion_source) // (2 * motion_length)]
        for frame in range(motion_length)
    ]
    tail_hold = count - opening - motion_length - closing
    result = [*range(opening), *stretched, *([last_pose] * tail_hold), *range(last_pose + 1, PAGE_FRAMES)]
    assert len(result) == count and sorted(set(result)) == list(range(PAGE_FRAMES))
    return result


def stage_audio(work, paths, captions=None):
    is_original = captions is None
    if is_original:
        captions = BOOK_CAPTIONS
    pages = []
    start_frame = 0
    with wave.open(str(work / "narration.wav"), "wb") as track:
        track.setparams((1, 2, SAMPLE_RATE, 0, "NONE", "not compressed"))
        for number, ((_, caption), path) in enumerate(zip(captions, paths, strict=True), 1):
            metadata = json.loads(subprocess.check_output([
                "ffprobe", "-v", "error", "-show_entries", "format_tags=comment", "-of", "json", path,
            ]))
            comment = metadata["format"].get("tags", {}).get("comment", "")
            if comment.startswith(TRANSCRIPT_PREFIX) and comment.removeprefix(TRANSCRIPT_PREFIX) != caption:
                raise ValueError(f"Page {number}: recording and caption differ. Run narrate.py --page {number}.")
            pcm = subprocess.check_output([
                "ffmpeg", "-v", "error", "-nostdin", "-i", path, "-map", "0:a:0",
                "-ac", "1", "-ar", str(SAMPLE_RATE), "-f", "s16le", "pipe:",
            ])
            samples = np.frombuffer(pcm, dtype="<i2")
            # Detect voice only to place the head/tail margins. Preserve the line's internal pauses.
            active = np.flatnonzero(np.abs(samples.astype(np.int32)) >= 90)
            if not active.size:
                raise ValueError(f"Page {number}: no audible samples in {path}")
            first_voice, last_voice = int(active[0]), int(active[-1]) + 1
            cut_start = max(0, first_voice - round(0.03 * SAMPLE_RATE))
            cut_end = min(len(samples), last_voice + round(0.055 * SAMPLE_RATE))
            half_second = SAMPLE_RATE // 2
            speech_length = last_voice - first_voice
            ideal_samples = VOICE_LEAD + speech_length + half_second
            frame_count = max(PAGE_FRAMES, (ideal_samples + SAMPLES_PER_FRAME // 2) // SAMPLES_PER_FRAME)
            frame_samples = frame_count * SAMPLES_PER_FRAME
            # A short line starts later so the animation plays all poses and
            # the page still ends exactly half a second after the last word.
            speech_end = frame_samples - half_second
            speech_start = speech_end - speech_length
            lead = speech_start - (first_voice - cut_start)
            audio = bytes(lead * 2) + pcm[cut_start * 2:cut_end * 2]
            track.writeframes(audio + bytes(frame_samples * 2 - len(audio)))
            base = start_frame * SAMPLES_PER_FRAME
            end_frame = start_frame + frame_count
            pages.append(Page(number, caption, start_frame, end_frame, base + speech_start,
                              base + speech_end, []))
            start_frame = end_frame

    motion_ends = [
        (page.speech_end_sample + SAMPLES_PER_FRAME - 1) // SAMPLES_PER_FRAME - page.start_frame
        for page in pages
    ]
    # The farmer's hoe stroke plays at the same pace on the first two pages.
    if is_original:
        motion_ends[:2] = [min(motion_ends[:2])] * 2
    for page, motion_end in zip(pages, motion_ends, strict=True):
        count = page.end_frame - page.start_frame
        page.original_frames = page_frames(page.number if is_original else 0, count, motion_end)
    timeline = [asdict(page) for page in pages]
    (work / "timing.json").write_text(json.dumps(timeline, ensure_ascii=False, indent=2), encoding="utf-8")
    return timeline


def render_video(pages, source, font_path, title, stream):
    papers, expanded_size = make_paper(font_path, title, [("", page["text"]) for page in pages])
    crop = ":".join(map(str, (*ART_SIZE, *ART_ORIGIN)))
    frame_bytes = ART_SIZE[0] * ART_SIZE[1] * 3
    with subprocess.Popen([
        "ffmpeg", "-v", "error", "-nostdin", "-i", source, "-map", "0:v:0",
        "-vf", f"crop={crop}", "-pix_fmt", "rgb24", "-f", "rawvideo", "pipe:",
    ], stdout=subprocess.PIPE) as decoder:
        for page, paper in zip(pages, papers, strict=True):
            repetitions = Counter(page["original_frames"])
            for pose in range(PAGE_FRAMES):
                raw = decoder.stdout.read(frame_bytes)
                if len(raw) != frame_bytes:
                    raise ValueError(f"Missing frame on page {page['number']}")
                art = Image.frombytes("RGB", ART_SIZE, raw).resize(expanded_size, Image.Resampling.LANCZOS)
                rendered = paper.copy()
                rendered.paste(art, (0, EXPANDED_TOP))
                data = rendered.tobytes()
                for _ in range(repetitions[pose]):
                    stream.write(data)
        if decoder.stdout.read(1) or decoder.wait():
            raise ValueError("Scene master does not match the page count")


def rebuild_scene_master(destination):
    paper = Image.new("RGBA", PAGE_SIZE, "#f9f1e1")
    pages = make_pages()
    if len(pages) != len(BOOK_CAPTIONS):
        raise ValueError("Scene and caption counts differ")
    encode(chain.from_iterable(paper_frames(paper, page) for page in pages), MP4_OPTIONS, destination)


PRESETS = {
    "original": PAGE_SIZE,
    "landscape": (1920, 1080),
    "portrait": (1080, 1920),
    "square": (1080, 1080),
}


def approve(work, master):
    """Install a verified edition and backup together, rolling back failed replacements."""
    from backup import ARCHIVE_NAME, ROOT, backup

    files = {FILM: work / "film.mp4", HERE / "timing.json": work / "timing.json"}
    if master.parent == work:
        files[HERE / "scene-master.mp4"] = master
    archive = ROOT / f"{ARCHIVE_NAME}.zip"
    backup(work / "edition.zip", files)
    files[archive] = work / "edition.zip"
    previous = {}
    for target in files:
        if target.exists():
            copy = work / ("old-" + target.name)
            shutil.copy2(target, copy)
            previous[target] = copy
    installed = []
    try:
        for target, source in files.items():
            source.replace(target)
            installed.append(target)
    except BaseException:
        for target in reversed(installed):
            if target in previous:
                previous[target].replace(target)
            else:
                target.unlink(missing_ok=True)
        raise


def export(destination=None, *, rebuild_scenes=False, template=None, preset="original", approve_book=False):
    if approve_book:
        if destination or template or preset != "original":
            raise ValueError("--approve only accepts the original book and format")
        destination = FILM
    elif not destination or destination.exists():
        raise ValueError("Choose a new output filename for your preview")
    if template and rebuild_scenes:
        raise ValueError("Custom templates use their own scene master")

    title = BOOK_TITLE
    font = HERE / "font/MaShanZheng-Regular.ttf"
    master = HERE / "scene-master.mp4"
    captions = None
    takes = [HERE / "audio" / f"take-{i:02d}.wav" for i in range(1, len(BOOK_CAPTIONS) + 1)]
    if template:
        book = json.loads(template.read_text(encoding="utf-8"))
        title = book["title"]
        master = template.parent / book["master"]
        if "font" in book:
            font = template.parent / book["font"]
        captions = [("", item["text"]) for item in book["pages"]]
        takes = [template.parent / item["audio"] for item in book["pages"]]
        if not title or not captions:
            raise ValueError("A book needs a title and at least one page")

    with TemporaryDirectory(dir=destination.parent, prefix=".export-") as directory:
        work = Path(directory)
        pages = stage_audio(work, takes, captions)
        if rebuild_scenes:
            master = work / "scene-master.mp4"
            rebuild_scene_master(master)
        width, height = PRESETS[preset]
        filters = []
        if preset != "original":
            filters = ["-vf", f"scale={width}:{height}:force_original_aspect_ratio=decrease:"
                       f"force_divisible_by=2,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:0xf9f1e1,setsar=1"]
        movie = work / "film.mp4"
        with subprocess.Popen([
            "ffmpeg", "-v", "error", "-nostdin", "-f", "rawvideo", "-pixel_format", "rgb24",
            "-video_size", f"{PAGE_SIZE[0]}x{PAGE_SIZE[1]}", "-framerate", str(FPS), "-i", "pipe:",
            "-i", work / "narration.wav", "-map", "0:v:0", "-map", "1:a:0", *filters,
            "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "slow", "-crf", "12",
            "-profile:v", "high", "-c:a", "aac", "-b:a", "192k", "-metadata:s:a:0",
            "language=zho" if not template else "language=und",
            "-movie_timescale", str(SAMPLE_RATE), "-movflags", "+faststart", movie,
        ], stdin=subprocess.PIPE) as encoder:
            render_video(pages, master, font, title, encoder.stdin)
            encoder.stdin.close()
            if encoder.wait():
                raise RuntimeError("MP4 export failed")
        verify(movie, pages, (width, height))
        if approve_book:
            approve(work, master)
        else:
            movie.replace(destination)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Export a narrated cut-paper storybook.")
    parser.add_argument("output", nargs="?", type=Path, help="new MP4 filename")
    parser.add_argument("--rebuild-scenes", action="store_true", help="render animation from editable assets")
    parser.add_argument("--approve", action="store_true", help="update the approved movie, timing, master and ZIP")
    parser.add_argument("--template", type=Path, help="JSON book with a scene master and one recording per page")
    parser.add_argument("--preset", choices=PRESETS, default="original")
    args = parser.parse_args()
    export(args.output, rebuild_scenes=args.rebuild_scenes, template=args.template,
           preset=args.preset, approve_book=args.approve)
