import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.request import urlopen

import nbformat

book = nbformat.read(
    Path(__file__).resolve().parents[1] / "DNB1ST_Voice_Engine.ipynb", 4
)
env = {}
for cell in book.cells:
    if cell.cell_type == "code":
        compile(cell.source, "notebook", "exec")
for cell in book.cells[4:6]:
    exec(cell.source, env)


class Engine(unittest.TestCase):
    def test_ui(self):
        nbformat.validate(book)
        demo = env["demo"]
        demo.launch(share=False, prevent_thread_lock=True)
        try:
            with urlopen(demo.local_url + "config", timeout=5) as response:
                self.assertEqual(len(json.load(response)["dependencies"]), 2)
        finally:
            demo.close()

    def test_guards(self):
        rows = env["ROWS"]
        with self.assertRaises(PermissionError):
            env["render"](rows, "unknown.wav")
        for bad in [
            rows[:-1],
            [["", 1, 0]] * 40,
            [["тест", 2, 0]] * 40,
            [["тест", 1, 5]] * 40,
        ]:
            with self.assertRaises(ValueError):
                env["validate"](bad)

    def test_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            go = Path(tmp) / "go.wav"
            subprocess.run(
                ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=duration=1", go],
                check=True,
            )
            with patch.dict(
                env, synth=lambda text, path, sample: path.write_bytes(go.read_bytes())
            ):
                rows = [list(row) for row in env["ROWS"]]
                rows[0] = ["Тест?", 1.25, 2]
                preview = env["render"](rows, preview=1, root=tmp)
                folder = env["render"](rows, go=go, root=tmp)
            self.assertEqual(go.read_bytes(), (folder / "go.wav").read_bytes())
            clips = json.loads((folder / "voice-manifest.json").read_text())["clips"]
            self.assertEqual(len(set(c["id"] for c in clips)), 41)
            self.assertEqual(clips[-1]["id"], "go")
            self.assertEqual(
                preview.read_bytes(), (folder / clips[0]["wav"]).read_bytes()
            )
            self.assertLess(clips[0]["seconds"], 0.9)
            for clip in clips:
                for ext, codec in [("wav", "pcm_s16le"), ("ogg", "opus")]:
                    info = subprocess.check_output(
                        [
                            "ffprobe",
                            "-v",
                            "error",
                            "-show_entries",
                            "stream=codec_name,sample_rate",
                            "-of",
                            "json",
                            folder / clip[ext],
                        ]
                    )
                    self.assertEqual(
                        json.loads(info)["streams"],
                        [dict(codec_name=codec, sample_rate="48000")],
                    )
