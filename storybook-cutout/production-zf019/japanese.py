"""Mux Japanese narration into a web copy without re-encoding the artwork."""
import json
from pathlib import Path
import subprocess

from verify import FILM, HERE, verify


def build(movie):
    pages = json.loads((HERE / "timing.json").read_text(encoding="utf-8"))
    lines = json.loads((HERE / "ja.json").read_text(encoding="utf-8"))
    narration = bytearray()
    for page, line in zip(pages, lines, strict=True):
        take = HERE / "audio-ja" / f"take-{page['number']:02d}.flac"
        metadata = json.loads(subprocess.check_output([
            "ffprobe", "-v", "error", "-show_entries", "format=duration:format_tags=comment",
            "-of", "json", take,
        ]))["format"]
        if metadata["tags"]["comment"] != line["text"].replace("\n", ""):
            raise ValueError(f"Japanese caption and take differ: {take}")
        count = (page["end_frame"] - page["start_frame"]) * 8000
        # Allow a short lead-in and half a second after each line.
        seconds = count / 48000 - 0.62
        speed = max(0.85, float(metadata["duration"]) / seconds)
        if speed > 1.25:
            raise ValueError(f"Record a shorter Japanese take: {take}")
        samples = subprocess.check_output([
            "ffmpeg", "-nostdin", "-v", "error", "-i", take, "-af", f"atempo={speed}",
            "-ac", "1", "-ar", "48000", "-f", "s16le", "pipe:",
        ])
        lead = count - 24000 - len(samples) // 2
        if lead < 0:
            raise ValueError(f"Japanese recording exceeds its page: {take}")
        narration.extend(bytes(lead * 2) + samples + bytes(48000))

    subprocess.run([
        "ffmpeg", "-nostdin", "-v", "error", "-i", FILM, "-f", "s16le", "-ac", "1", "-ar", "48000",
        "-i", "pipe:", "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac",
        "-b:a", "192k", "-metadata:s:a:0", "language=jpn", "-movflags", "+faststart", movie,
    ], input=narration, check=True)
    verify(movie, pages)
    return pages, lines


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    build(parser.parse_args().output)
