"""Length field of single-level DXT textures.

Pillow writes (width + 3) * 4 into dwPitchOrLinearSize of the DXT files it saves; the format asks for the byte
count of the top level. The game shows such files, but other readers may trust the field.
"""

from __future__ import annotations

import struct

_BLOCK_BYTES = {b"DXT1": 8, b"DXT3": 16, b"DXT5": 16}


def dxt_top_level_size(header: bytes) -> int | None:
    """Bytes of the top level (one face), or None when the file is not DXT1/3/5."""
    block = _BLOCK_BYTES.get(header[84:88]) if header[:4] == b"DDS " and len(header) >= 128 else None
    if block is None:
        return None
    height, width = struct.unpack_from("<2I", header, 12)
    return max(1, (width + 3) // 4) * max(1, (height + 3) // 4) * block


def has_wrong_length_field(header: bytes) -> bool:
    size = dxt_top_level_size(header)
    return size is not None and struct.unpack_from("<I", header, 20)[0] != size


def with_length_field(data: bytes) -> bytes:
    """The same file with the correct length field; other formats and the pixel data are returned unchanged."""
    size = dxt_top_level_size(data)
    return data if size is None else data[:20] + struct.pack("<I", size) + data[24:]
