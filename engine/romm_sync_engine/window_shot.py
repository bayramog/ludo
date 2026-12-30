"""The picture of the window in front, as a BMP on stdout.

Run as: python -I -S window_shot.py <word>...   Only a window whose class or
title has one of the words is taken: whatever else is in front isn't the game.

A process of its own because Xlib ends the program on an error, a window that
closes under it say. X11 only (XWayland included); under Wayland nobody may look
at another program's window. Works on a stopped program too.
"""
import ctypes
import struct
import sys
from ctypes import (POINTER, byref, c_char_p, c_int, c_long, c_ubyte, c_uint, c_ulong,
                    c_void_p, string_at)


class XImage(ctypes.Structure):
    _fields_ = [('width', c_int), ('height', c_int), ('xoffset', c_int), ('format', c_int),
                ('data', c_void_p), ('byte_order', c_int), ('bitmap_unit', c_int),
                ('bitmap_bit_order', c_int), ('bitmap_pad', c_int), ('depth', c_int),
                ('bytes_per_line', c_int), ('bits_per_pixel', c_int),
                ('red_mask', c_ulong), ('green_mask', c_ulong), ('blue_mask', c_ulong)]


def main(words):
    x = ctypes.CDLL('libX11.so.6')
    x.XOpenDisplay.restype = c_void_p
    x.XOpenDisplay.argtypes = [c_char_p]
    x.XDefaultRootWindow.restype = c_ulong
    x.XDefaultRootWindow.argtypes = [c_void_p]
    x.XInternAtom.restype = c_ulong
    x.XInternAtom.argtypes = [c_void_p, c_char_p, c_int]
    x.XGetWindowProperty.argtypes = [
        c_void_p, c_ulong, c_ulong, c_long, c_long, c_int, c_ulong, POINTER(c_ulong),
        POINTER(c_int), POINTER(c_ulong), POINTER(c_ulong), POINTER(POINTER(c_ubyte))]
    x.XGetGeometry.argtypes = [
        c_void_p, c_ulong, POINTER(c_ulong), POINTER(c_int), POINTER(c_int),
        POINTER(c_uint), POINTER(c_uint), POINTER(c_uint), POINTER(c_uint)]
    x.XGetImage.restype = POINTER(XImage)
    x.XGetImage.argtypes = [c_void_p, c_ulong, c_int, c_int, c_uint, c_uint, c_ulong, c_int]
    dpy = x.XOpenDisplay(None)
    if not dpy:
        return 1

    def prop(win, name):
        kind, fmt, n, rest = c_ulong(), c_int(), c_ulong(), c_ulong()
        data = POINTER(c_ubyte)()
        if x.XGetWindowProperty(dpy, win, x.XInternAtom(dpy, name, 0), 0, 1024, 0, 0,
                                byref(kind), byref(fmt), byref(n), byref(rest),
                                byref(data)) or not data:
            return b''
        # A 32-bit property comes as C longs.
        size = ctypes.sizeof(c_long) if fmt.value == 32 else fmt.value // 8
        return string_at(data, n.value * size)

    raw = prop(x.XDefaultRootWindow(dpy), b'_NET_ACTIVE_WINDOW')
    win = struct.unpack_from('L', raw)[0] if len(raw) >= ctypes.sizeof(c_long) else 0
    if not win:
        return 1
    named = (prop(win, b'WM_CLASS') + prop(win, b'_NET_WM_NAME') + prop(win, b'WM_NAME')).lower()
    if not any(w.lower().encode() in named for w in words):
        return 1
    root, ox, oy = c_ulong(), c_int(), c_int()
    w, h, border, depth = c_uint(), c_uint(), c_uint(), c_uint()
    if not x.XGetGeometry(dpy, win, byref(root), byref(ox), byref(oy), byref(w), byref(h),
                          byref(border), byref(depth)):
        return 1
    image = x.XGetImage(dpy, win, 0, 0, w, h, c_ulong(-1).value, 2)   # ZPixmap
    if not image:
        return 1
    im = image.contents
    # The one layout every desktop uses: 8 bits each, blue first.
    if (im.bits_per_pixel, im.byte_order, im.red_mask, im.blue_mask) != (32, 0, 0xff0000, 0xff):
        return 1
    size = im.bytes_per_line * im.height
    out = sys.stdout.buffer
    # A negative height: rows from the top.
    out.write(struct.pack('<2sIHHI', b'BM', 54 + size, 0, 0, 54)
              + struct.pack('<IiiHHIIiiII', 40, im.bytes_per_line // 4, -im.height, 1, 32,
                            0, size, 0, 0, 0, 0))
    out.write(string_at(im.data, size))
    out.flush()
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
