"""Regression tests for the dependency-free branding gate."""

import importlib.util
from pathlib import Path
import struct
import unittest
import zlib

SPEC = importlib.util.spec_from_file_location(
    "verify_branding", Path(__file__).resolve().parents[1] / "verify_branding.py"
)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def chunk(kind, payload):
    return (
        struct.pack(">I", len(payload))
        + kind
        + payload
        + struct.pack(">I", zlib.crc32(kind + payload) & 0xFFFFFFFF)
    )


def fixture(raw=None, compressed=None, size=(2, 2)):
    if raw is None:
        raw = (b"\x00" + b"\x11\x33\x55\xff" * size[0]) * size[1]
    if compressed is None:
        compressed = zlib.compress(raw)
    return (
        MODULE.SIGNATURE
        + chunk(b"IHDR", struct.pack(">IIBBBBB", *size, 8, 6, 0, 0, 0))
        + chunk(b"IDAT", compressed)
        + chunk(b"IEND", b"")
    )


class BrandingTests(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(MODULE.verify_png(fixture(), (2, 2)), (2, 2))

    def test_wrong_dimensions(self):
        with self.assertRaisesRegex(ValueError, "dimensions"):
            MODULE.verify_png(fixture(), (3, 2))

    def test_bad_crc(self):
        data = bytearray(fixture())
        data[45] ^= 1
        with self.assertRaisesRegex(ValueError, "CRC"):
            MODULE.verify_png(data, (2, 2))

    def test_truncated(self):
        with self.assertRaisesRegex(ValueError, "truncated|missing"):
            MODULE.verify_png(fixture()[:-5], (2, 2))

    def test_missing_iend(self):
        with self.assertRaisesRegex(ValueError, "missing IEND"):
            MODULE.verify_png(fixture()[:-12], (2, 2))

    def test_bad_deflate_with_valid_crc(self):
        with self.assertRaisesRegex(ValueError, "compressed pixel data"):
            MODULE.verify_png(fixture(compressed=b"invalid zlib"), (2, 2))

    def test_short_scanlines(self):
        with self.assertRaisesRegex(ValueError, "decompressed pixel data"):
            MODULE.verify_png(fixture(raw=b"\x00" * 17), (2, 2))

    def test_bad_filter(self):
        with self.assertRaisesRegex(ValueError, "scanline filter"):
            MODULE.verify_png(fixture(raw=(b"\x05" + b"\xff" * 8) * 2), (2, 2))

    def test_trailing_bytes(self):
        with self.assertRaisesRegex(ValueError, "trailing bytes"):
            MODULE.verify_png(fixture() + b"x", (2, 2))


if __name__ == "__main__":
    unittest.main()
