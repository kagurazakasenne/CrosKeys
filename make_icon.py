# -*- coding: utf-8 -*-
"""Render the app icon to a multi-size .ico (PNG-in-ICO, Vista+)."""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QBuffer, QIODevice  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402

from croskeys.ui import icons  # noqa: E402

SIZES = [16, 24, 32, 48, 64, 128, 256]


def png_bytes(size):
    pm = icons.app_icon_pixmap(size)
    buf = QBuffer()
    buf.open(QIODevice.WriteOnly)
    pm.save(buf, "PNG")
    return bytes(buf.data())


def main(out_path):
    app = QGuiApplication(sys.argv)  # noqa: F841
    blobs = [(s, png_bytes(s)) for s in SIZES]
    n = len(blobs)
    header = struct.pack("<HHH", 0, 1, n)
    offset = 6 + 16 * n
    entries, data = b"", b""
    for s, blob in blobs:
        w = 0 if s >= 256 else s
        h = 0 if s >= 256 else s
        entries += struct.pack("<BBBBHHII", w, h, 0, 0, 1, 32, len(blob), offset)
        offset += len(blob)
        data += blob
    with open(out_path, "wb") as f:
        f.write(header + entries + data)
    print("wrote", out_path, os.path.getsize(out_path), "bytes")


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "app.ico"
    main(out)
