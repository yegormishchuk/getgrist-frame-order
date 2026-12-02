import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]


class RuntimeTests(unittest.TestCase):
    def run_cli(self, directory, *args):
        return subprocess.run([sys.executable, str(ROOT / 'order.py'), str(directory), *args], capture_output=True, text=True)

    def test_empty_input(self):
        with tempfile.TemporaryDirectory() as directory:
            result = self.run_cli(directory)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout, '')

    def test_every_filename_once_and_deadline(self):
        with tempfile.TemporaryDirectory() as directory:
            for name in ['a space.png', 'b.png', 'c.png']:
                cv2.imwrite(str(Path(directory) / name), np.zeros((25, 50, 3), np.uint8))
            (Path(directory) / 'ignore.txt').write_text('ignored')
            result = self.run_cli(directory, '--time-limit', '0')
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertCountEqual(result.stdout.splitlines(), ['a space.png', 'b.png', 'c.png'])

    def test_invalid_image_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / 'bad.png').write_text('bad')
            result = self.run_cli(directory)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, '')

    def test_resize_and_modes(self):
        from frame_order.config import Config
        from frame_order.frames import FrameStore
        with tempfile.TemporaryDirectory() as directory:
            cv2.imwrite(str(Path(directory) / 'a.png'), np.zeros((400, 800), np.uint8))
            cv2.imwrite(str(Path(directory) / 'b.png'), np.zeros((400, 800, 4), np.uint8))
            store = FrameStore(Path(directory), Config(max_dimension=100))
            self.assertEqual(store.image(0).shape, (50, 100))
            self.assertEqual(store.thumbnail(1).ndim, 3)

    def test_cli_overrides(self):
        from frame_order.config import load_config
        config = load_config(None, {'time_limit': 3, 'neighbors': 4})
        self.assertEqual(config.time_limit, 3)
        self.assertEqual(config.neighbors, 4)
        with self.assertRaises(ValueError):
            load_config(None, {'neighbors': -1})

    def test_one_and_two_frames(self):
        with tempfile.TemporaryDirectory() as directory:
            for count in (1, 2):
                cv2.imwrite(str(Path(directory) / f'{count}.png'), np.zeros((12, 12, 3), np.uint8))
                result = self.run_cli(directory)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(len(result.stdout.splitlines()), count)


if __name__ == '__main__':
    unittest.main()
