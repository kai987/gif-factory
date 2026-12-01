import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import wave

import render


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


if __name__ == "__main__":
    unittest.main()
