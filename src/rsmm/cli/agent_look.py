"""`rsmm agent look`: a screenshot of the game window, so an agent can see
where its presses went (which button has focus, what a dialog says).

Taken from outside the game, with the stdlib only: on Linux (X11) `xwd`
captures the window and this module turns the XWD dump into a PNG; on Windows
PowerShell copies the window's screen area. Wayland has no capture a program
may take without asking, so it is refused there.
"""
from __future__ import annotations

import os
import re
import struct
import subprocess
import sys
import zlib
from pathlib import Path

WINDOW_CLASS = "steam_app_2071280"   # Proton names the game's X11 window class by app id


class LookError(RuntimeError):
    pass


def _png(width: int, height: int, rgb_rows: list[bytes]) -> bytes:
    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(
            ">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    raw = b"".join(b"\x00" + r for r in rgb_rows)
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


def xwd_to_png(data: bytes, half: bool = False) -> bytes:
    """A 24- or 32-bit TrueColor XWD dump (what `xwd` writes; which one
    depends on the window's visual) as a PNG; `half` keeps every other pixel
    and row."""
    if len(data) < 100:
        raise LookError("xwd output is too short")
    h = struct.unpack(">25I", data[:100])
    header_size, fmt, width, height = h[0], h[2], h[4], h[5]
    byte_order, bpp, stride = h[7], h[11], h[12]
    masks, ncolors = h[14:17], h[19]
    rgb = ((0xFF0000, 0xFF00, 0xFF), (0xFF, 0xFF00, 0xFF0000))
    if fmt != 2 or bpp not in (24, 32) or masks not in rgb:
        raise LookError(f"unsupported xwd layout (format {fmt}, {bpp} bpp, masks {masks})")
    start = header_size + 12 * ncolors
    if len(data) < start + stride * height:
        raise LookError("xwd output is truncated")
    # Byte offset of red/green/blue inside each 3- or 4-byte pixel.
    size = bpp // 8
    shift = {0xFF: 0, 0xFF00: 1, 0xFF0000: 2}
    pos = [shift[m] if byte_order == 0 else size - 1 - shift[m] for m in masks]
    step = size * 2 if half else size
    w = (width + 1) // 2 if half else width
    rows = []
    for y in range(0, height, 2 if half else 1):
        src = data[start + y * stride: start + y * stride + width * size]
        out = bytearray(w * 3)
        for c in range(3):
            out[c::3] = src[pos[c]::step][:w]
        rows.append(bytes(out))
    return _png(w, len(rows), rows)


def _x11_window() -> str:
    tree = subprocess.run(["xwininfo", "-root", "-tree"], capture_output=True,
                          text=True, check=False).stdout
    best, area = None, 0
    for line in tree.splitlines():
        if f'"{WINDOW_CLASS}"' not in line:
            continue
        m = re.match(r"\s*(0x[0-9a-f]+).*?(\d+)x(\d+)[+-]", line)
        if m and int(m[2]) * int(m[3]) > area:
            best, area = m[1], int(m[2]) * int(m[3])
    if not best:
        raise LookError("no game window found (is the game running?)")
    return best


def capture_linux(half: bool = False) -> bytes:
    if os.environ.get("XDG_SESSION_TYPE") == "wayland" and not os.environ.get("DISPLAY"):
        raise LookError("Wayland: no screenshot without a prompt; log in to an X11 session")
    try:
        win = _x11_window()
        dump = subprocess.run(["xwd", "-id", win, "-silent"], capture_output=True,
                              check=True).stdout
    except FileNotFoundError as e:
        raise LookError(f"{e.filename} is not installed (package x11-apps)") from None
    except subprocess.CalledProcessError as e:
        raise LookError(f"xwd failed: {e.stderr.decode(errors='replace').strip()}") from None
    return xwd_to_png(dump, half)


_PS = r"""
Add-Type -AssemblyName System.Drawing
Add-Type @'
using System; using System.Runtime.InteropServices;
public struct RECT { public int L, T, R, B; }
public static class W {
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
}
'@
$p = Get-Process Ravenswatch -ErrorAction SilentlyContinue |
  Where-Object { $_.MainWindowHandle -ne 0 } | Select-Object -First 1
if (-not $p) { Write-Error "no game window found (is the game running?)"; exit 2 }
$r = New-Object RECT; [W]::GetWindowRect($p.MainWindowHandle, [ref]$r) | Out-Null
$b = New-Object System.Drawing.Bitmap ($r.R - $r.L), ($r.B - $r.T)
$g = [System.Drawing.Graphics]::FromImage($b)
$g.CopyFromScreen($r.L, $r.T, 0, 0, $b.Size)
$b.Save($env:RSMM_LOOK_OUT, [System.Drawing.Imaging.ImageFormat]::Png)
"""


def capture_windows(out: Path) -> None:
    # ponytail: copies the screen area, so a window covered by another shows that one.
    r = subprocess.run(["powershell", "-NoProfile", "-Command", _PS],
                       capture_output=True, text=True, check=False,
                       env={**os.environ, "RSMM_LOOK_OUT": str(out.resolve())})
    if r.returncode != 0:
        raise LookError(r.stderr.strip() or "PowerShell capture failed")


def look(out: Path, half: bool = False) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    if sys.platform == "win32":
        capture_windows(out)
    else:
        out.write_bytes(capture_linux(half))
    return out
