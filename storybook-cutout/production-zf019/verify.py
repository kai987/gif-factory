"""Check narration timing and decode both streams before publishing a book."""
import json
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
FILM = HERE.parent / "output-narrated-zf019/shou-zhu-dai-tu.mp4"


def verify(movie, pages, size=(1200, 960)):
    expected = 0
    for number, page in enumerate(pages, 1):
        start, end = page["start_frame"], page["end_frame"]
        if page["number"] != number or start != expected or end <= start:
            raise ValueError(f"Page {number}: non-contiguous timeline")
        if end * 8000 - page["speech_end_sample"] != 24000:
            raise ValueError(f"Page {number}: expected a half-second pause")
        if not start * 8000 <= page["speech_start_sample"] < page["speech_end_sample"]:
            raise ValueError(f"Page {number}: narration outside page")
        poses = page["original_frames"]
        if len(poses) != end - start or poses != sorted(poses) or set(poses) != set(range(18)):
            raise ValueError(f"Page {number}: incomplete animation")
        expected = end

    info = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-count_frames", "-show_streams", "-of", "json", movie,
    ]))
    video, audio = info["streams"]
    if (video["width"], video["height"]) != size or video["avg_frame_rate"] != "6/1":
        raise ValueError("Unexpected image size or frame rate")
    if video["codec_name"] != "h264" or int(video["nb_read_frames"]) != expected:
        raise ValueError("Invalid video stream or frame count")
    if audio["codec_name"] != "aac" or int(audio["sample_rate"]) != 48000:
        raise ValueError("Expected 48 kHz AAC narration")
    if abs(float(audio["duration"]) - expected / 6) > 0.025:
        raise ValueError("Narration length differs from video")
    subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-nostdin", "-i", movie,
                    "-map", "0:v", "-map", "0:a", "-f", "null", "-"], check=True)


if __name__ == "__main__":
    from tempfile import TemporaryDirectory
    from render import stage_audio

    pages = json.loads((HERE / "timing.json").read_text(encoding="utf-8"))
    with TemporaryDirectory() as directory:
        work = Path(directory)
        stage_audio(work, sorted((HERE / "audio").glob("take-*.wav")))
        if json.loads((work / "timing.json").read_text(encoding="utf-8")) != pages:
            raise ValueError("WAVs and saved timing differ. Review and approve the export.")
    verify(FILM, pages)
    print(f"Verified {len(pages)} pages and {pages[-1]['end_frame']} frames.")
