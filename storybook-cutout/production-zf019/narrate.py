"""Record a single page with the approved J voice."""

import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from story import BOOK_CAPTIONS, TRANSCRIPT_PREFIX

MODEL = "hexgrad/Kokoro-82M-v1.1-zh"
REVISION = "01e7505bd6a7a2ac4975463114c3a7650a9f7218"


def record(page):
    import soundfile as sf
    import torch
    from huggingface_hub import hf_hub_download
    from kokoro import KModel, KPipeline

    caption = BOOK_CAPTIONS[page - 1][1]
    torch.set_num_threads(3)
    torch.manual_seed(2026)
    model = KModel(
        repo_id=MODEL,
        config=hf_hub_download(MODEL, "config.json", revision=REVISION),
        model=hf_hub_download(MODEL, "kokoro-v1_1-zh.pth", revision=REVISION),
    ).eval()
    pipeline = KPipeline(lang_code="z", repo_id=MODEL, model=model, device="cpu")
    destination = HERE / "audio" / f"take-{page:02d}.wav"
    with TemporaryDirectory(dir=destination.parent) as directory:
        raw = Path(directory) / "speech.wav"
        with torch.inference_mode(), sf.SoundFile(raw, "w", 24000, 1, subtype="FLOAT") as wav:
            for result in pipeline(caption, voice=str(HERE / "voice/zf_019.pt"), speed=1.06):
                wav.write(result.audio.numpy())
            if wav.tell() == 0:
                raise ValueError(f"Page {page}: Kokoro returned no speech")
        input_args = ["ffmpeg", "-nostdin", "-hide_banner", "-nostats", "-i", str(raw)]
        pace = "atempo=1.0785"
        # Measure first so the final gain preserves the voice's dynamics.
        report = subprocess.run(input_args + [
            "-af", f"{pace},loudnorm=I=-21:TP=-1.5:LRA=7:print_format=json", "-f", "null", "-",
        ], check=True, capture_output=True, text=True).stderr
        levels, _ = json.JSONDecoder().raw_decode(report[report.rindex("{"):])
        gain = min(-21 - float(levels["input_i"]), -1.5 - float(levels["input_tp"]))
        ready = Path(directory) / "take.wav"
        subprocess.run(input_args + [
            "-loglevel", "error", "-af", f"{pace},volume={gain:.3f}dB",
            "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le",
            "-metadata", f"comment={TRANSCRIPT_PREFIX}{caption}", str(ready),
        ], check=True)
        ready.replace(destination)
    print(destination)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--page", type=int, required=True, choices=range(1, len(BOOK_CAPTIONS) + 1))
    record(parser.parse_args().page)
