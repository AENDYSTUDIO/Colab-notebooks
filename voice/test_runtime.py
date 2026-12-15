"""Offline checks. No speech or user samples are generated."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
from urllib.error import URLError
from urllib.request import urlopen
import json
import nbformat

nb = nbformat.read(
    Path(__file__).resolve().parents[1] / "DNB1ST_Voice_Engine_Runtime.ipynb", 4
)
nbformat.validate(nb)
env = {"VIBE": False}
for cell in nb.cells[1:]:
    compile(cell.source, "cell", "exec")
exec(nb.cells[2].source.removesuffix("check_runtime()\n"), env)
for cell in nb.cells[3:5]:
    exec(cell.source, env)


class Runtime(unittest.TestCase):
    def test_ui(self):
        demo = env["demo"]
        demo.launch(share=False, prevent_thread_lock=True)
        try:
            with urlopen(demo.local_url + "config", timeout=5) as r:
                self.assertEqual(len(json.load(r)["dependencies"]), 3)
        finally:
            demo.close()

    def test_proxy(self):
        with patch.dict(
            env,
            urlopen=Mock(
                side_effect=URLError("Tunnel connection failed: 403 Forbidden")
            ),
        ):
            self.assertIn("CONNECT", env["diagnose"]("https://example.invalid"))

    def test_local(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(env, LOCAL=tmp):
            with self.assertRaises(FileNotFoundError):
                env["piper_path"]()
            path = Path(tmp) / (env["MODEL"] + ".onnx")
            path.write_bytes(b"fixture")
            Path(str(path) + ".json").write_text("{}")
            self.assertEqual(path, env["piper_path"]())

    def test_access(self):
        with self.assertRaises(PermissionError):
            env["select"](None, False)
        with patch.dict(env, RIGHTS=True, VIBE=True, gpu=lambda: False):
            with self.assertRaises(PermissionError):
                env["select"]("ref.wav", False)
            self.assertEqual(env["select"]("ref.wav", True)[1][0], "Piper CPU")
            with self.assertRaises(ValueError):
                env["approve"](None, "A", None, False)
            with self.assertRaises(PermissionError):
                env["batch"](env["ROWS"], None, False, None, False, "A", None)

    def test_sample_change(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.dict(env, RIGHTS=True, VIBE=True, gpu=lambda: True),
        ):
            sample = Path(tmp) / "ref.wav"
            sample.write_bytes(b"fixture1")
            _, key = env["select"](sample, True)
            approval, _ = env["approve"](key, "A", sample, True)
            sample.write_bytes(b"fixture2")
            with self.assertRaises(PermissionError):
                env["batch"](env["ROWS"], sample, True, None, False, "A", approval)

    def test_three_then_forty(self):
        calls = []
        captured = []
        with tempfile.TemporaryDirectory() as tmp:

            def render(rows, *args):
                captured.extend(rows)
                return Path(tmp)

            with (
                patch.dict(
                    env,
                    RIGHTS=True,
                    synth=lambda text, *a: calls.append(text),
                    encode=lambda raw, folder, key, *a: dict(wav=key + ".wav"),
                    render=render,
                ),
                patch("tempfile.mkdtemp", return_value=tmp),
                patch("shutil.make_archive", return_value="pack.zip"),
            ):
                key, approval, status, *files = env["compare"](None, False)
                self.assertIsNone(approval)
                self.assertEqual(
                    calls,
                    [
                        "Приветствую. Добро пожаловать в Ди-эн-би Фёрст.",
                        "Инициализация нейронного ядра.",
                        "Внимание. Активирован режим Имба.",
                    ],
                )
                self.assertEqual(len(set(files)), 6)
                approved, _ = env["approve"](key, "B", None, False)
                with self.assertRaises(PermissionError):
                    env["batch"](env["ROWS"], None, False, None, False, "A", approved)
                env["batch"](env["ROWS"], None, False, None, False, "B", approved)
                self.assertEqual(len(captured), 40)
                self.assertEqual(captured[0][1:], [0.95, 1])
