"""Package the cut-paper edition and its editable sources."""

from argparse import ArgumentParser
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

HERE = Path(__file__).resolve().parent
BOOK = HERE.parent
ROOT = BOOK.parent
ARCHIVE_NAME = "守株待兔-J音色-制作备份"


def backup(destination, replacements=None):
    replacements = replacements or {}
    sources = [
        ROOT / "LICENSE",
        BOOK / "output-narrated-zf019/shou-zhu-dai-tu.mp4",
        BOOK / "story.py", *sorted(BOOK.glob("render_*.py")),
        *sorted((BOOK / "assets").glob("*.png")), *sorted((BOOK / "assets").glob("*.txt")),
        ROOT / "storybook-complete/assets/farmer-hoe.png", ROOT / "storybook-demo/assets/rabbit-poses.png",
        *(ROOT / "storybook-complete" / name for name in (
            "render_storybook.py", "render_field_time.py", "render_supper.py", "render_turn.py",
        )),
        *(HERE / name for name in (
            "render.py", "verify.py", "layout.py", "template.json", "ja.json", "japanese.py",
            "narrate.py", "backup.py", "test_editing.py", "requirements.txt",
            "requirements-voice.txt", "README.md", "scene-master.mp4", "timing.json",
            "font/MaShanZheng-Regular.ttf", "font/OFL.txt", "voice/zf_019.pt",
            "voice/README.md", "voice/LICENSE.txt",
        )),
        *(HERE / "audio-ja" / f"take-{number:02d}.flac" for number in range(1, 8)),
        *(HERE / "audio" / f"take-{number:02d}.wav" for number in range(1, 8)),
    ]
    with TemporaryDirectory(dir=destination.parent) as directory:
        staged = Path(directory) / "backup.zip"
        with ZipFile(staged, "w", compression=ZIP_DEFLATED, compresslevel=5) as archive:
            for path in sources:
                archive.write(replacements.get(path, path), Path(ARCHIVE_NAME) / path.relative_to(ROOT))
            archive.write(HERE / "README.md", f"{ARCHIVE_NAME}/README.md")
            archive.write(HERE / "requirements.txt", f"{ARCHIVE_NAME}/requirements.txt")
        with ZipFile(staged) as archive:
            bad_file = archive.testzip()
            if bad_file:
                raise ValueError(f"Damaged ZIP entry: {bad_file}")
        staged.replace(destination)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("output", nargs="?", type=Path, default=ROOT / f"{ARCHIVE_NAME}.zip")
    destination = parser.parse_args().output
    backup(destination)
    print(destination)
