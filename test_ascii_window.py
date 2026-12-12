import unittest

import numpy as np

from ascii_window import GlyphCache


class ColorQuantizationTests(unittest.TestCase):
    def test_all_channel_values_and_color_steps(self):
        for step in (*range(1, 257), 512, 10**20):
            cache = GlyphCache(None, step)
            for value in range(256):
                channels = (value, 255 - value, (value * 37) % 256)
                expected = tuple(min(v // step * step + step // 2, 255) for v in channels)
                actual = cache.quantize_color(np.array(channels, dtype=np.uint8))
                self.assertEqual(actual, expected, (step, channels))
                self.assertTrue(all(type(v) is int for v in actual))

    def test_nonpositive_step_uses_one(self):
        for step in (0, -1):
            cache = GlyphCache(None, step)
            self.assertEqual(cache.quantize_color(np.array([0, 128, 255], dtype=np.uint8)), (0, 128, 255))


if __name__ == "__main__":
    unittest.main()
