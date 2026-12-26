"""The length field of exported DXT textures (second read-only audit, December 2026).

Run: python -X utf8 -m unittest tools.test_v662_dds_header
"""

from __future__ import annotations

import io
import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

TOOLS = Path(__file__).resolve().parent
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import build_v690_ui_overhaul as overhaul  # noqa: E402
import check_mod  # noqa: E402
import slim_standalone_release as slim  # noqa: E402
from dds_header import dxt_top_level_size, has_wrong_length_field, with_length_field  # noqa: E402

SIZES = ((64, 64), (164, 54), (61, 30), (2, 1), (524, 74))


def pillow_dds(size: tuple[int, int], pixel_format: str | None) -> bytes:
    buf = io.BytesIO()
    options = {"pixel_format": pixel_format} if pixel_format else {}
    Image.effect_noise(size, 60).convert("RGBA").save(buf, format="DDS", **options)
    return buf.getvalue()


class LengthField(unittest.TestCase):
    def test_field_is_the_top_level_byte_count(self) -> None:
        for size in SIZES:
            for fmt in ("DXT1", "DXT5"):
                with self.subTest(size=size, fmt=fmt):
                    raw = pillow_dds(size, fmt)
                    fixed = with_length_field(raw)
                    self.assertEqual(struct.unpack_from("<I", fixed, 20)[0], len(raw) - 128)
                    self.assertFalse(has_wrong_length_field(fixed))
                    self.assertEqual(fixed[:20] + fixed[24:], raw[:20] + raw[24:], "only the field may change")
                    self.assertEqual(with_length_field(fixed), fixed)

    def test_uncompressed_and_foreign_files_stay_as_they_are(self) -> None:
        for data in (pillow_dds((61, 30), None), b"\x89PNG" + b"\0" * 200, b"DDS "):
            self.assertIsNone(dxt_top_level_size(data))
            self.assertFalse(has_wrong_length_field(data))
            self.assertEqual(with_length_field(data), data)

    def test_both_exporters_write_the_right_field(self) -> None:
        image = Image.effect_noise((61, 30), 60).convert("RGBA")
        for fmt in ("DXT1", "DXT5"):
            self.assertFalse(has_wrong_length_field(slim.encode_dds_single_mip(image, fmt)))
            self.assertFalse(has_wrong_length_field(slim.encode_dds_with_mipmaps(image, fmt)))
            spec = overhaul.AssetSpec("x.dds", image.size, "DDS", lambda: image, pixel_format=fmt)
            self.assertFalse(has_wrong_length_field(spec.render_bytes()[0]))


class ModTextures(unittest.TestCase):
    def test_check_finds_a_wrong_field_and_passes_a_right_one(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            mod = Path(tmp)
            raw = b"".join((pillow_dds((64, 64), "DXT5")[:20], struct.pack("<I", 268), pillow_dds((64, 64), "DXT5")[24:]))
            (mod / "wrong.dds").write_bytes(raw)
            (mod / "right.dds").write_bytes(with_length_field(raw))
            self.assertEqual(check_mod._dxt_length_field_items(mod), ["wrong.dds"])

    def test_no_new_texture_has_the_wrong_field(self) -> None:
        known = json.loads((TOOLS.parent / check_mod.V660_BASELINE_REL).read_text(encoding="utf-8"))["metrics"]["dxt_length_field"]["items"]
        self.assertEqual(set(check_mod._dxt_length_field_items(TOOLS.parent / "mod")) - set(known), set())


if __name__ == "__main__":
    unittest.main()
