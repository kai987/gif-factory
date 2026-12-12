import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import wave

import backup
import render
from verify import verify


class EditingTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.work = Path(temporary.name)
        self.takes = sorted((render.HERE / "audio").glob("take-*.wav"))

    def test_two_second_recording_keeps_all_poses_and_half_second_tail(self):
        short = self.work / "short.wav"
        with wave.open(str(self.takes[0]), "rb") as src, wave.open(str(short), "wb") as dst:
            dst.setparams(src.getparams())
            dst.writeframes(src.readframes(src.getframerate() * 2))
        render.stage_audio(self.work, [short, *self.takes[1:]])
        page = json.loads((self.work / "timing.json").read_text())[0]
        self.assertEqual(page["end_frame"], render.PAGE_FRAMES)
        self.assertEqual(page["original_frames"], list(range(render.PAGE_FRAMES)))
        self.assertEqual(page["end_frame"] * render.SAMPLES_PER_FRAME - page["speech_end_sample"], 24000)

    def test_caption_edit_identifies_the_take_to_record(self):
        captions = list(render.BOOK_CAPTIONS)
        title, caption = captions[3]
        captions[3] = (title, caption + "后来呢？")
        with patch.object(render, "BOOK_CAPTIONS", captions):
            with self.assertRaisesRegex(ValueError, r"narrate.py --page 4"):
                render.stage_audio(self.work, self.takes)

    def test_template_accepts_one_page_without_story_specific_timing(self):
        pages = render.stage_audio(self.work, self.takes[:1], render.BOOK_CAPTIONS[:1])
        self.assertEqual(len(pages), 1)
        self.assertEqual(set(pages[0]["original_frames"]), set(range(18)))

    def test_bad_pause_fails_before_encoding_is_checked(self):
        pages = json.loads((render.HERE / "timing.json").read_text(encoding="utf-8"))
        pages[-1]["speech_end_sample"] += 8000
        with self.assertRaisesRegex(ValueError, "half-second"):
            verify(self.work / "invalid.mp4", pages)

    def test_approval_rolls_back_if_final_zip_cannot_be_installed(self):
        staged = self.work / "staged"
        staged.mkdir()
        for name in ("film.mp4", "timing.json", "scene-master.mp4"):
            (staged / name).write_bytes(b"new")
            (self.work / name).write_bytes(b"approved")
        # Simulate a missing staged ZIP after the media files have been replaced.
        with patch.object(render, "HERE", self.work), patch.object(render, "FILM", self.work / "film.mp4"), \
                patch.object(backup, "ROOT", self.work), patch.object(backup, "backup"):
            with self.assertRaises(FileNotFoundError):
                render.approve(staged, staged / "scene-master.mp4")
        for name in ("film.mp4", "timing.json", "scene-master.mp4"):
            self.assertEqual((self.work / name).read_bytes(), b"approved")


if __name__ == "__main__":
    unittest.main()
