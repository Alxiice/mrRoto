"""Conversion of the images and masks to what the screen shows."""
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from PySide6.QtGui import QImage, qRgba

from rotoLib.sequence import View, openImage

# The sRGB curve as a table, with one entry per 16-bit value.
# Reading a table is much faster than computing the curve for each pixel.
_STEPS: np.ndarray = np.linspace(0, 1, 65536)
SRGB_TO_LINEAR: np.ndarray = np.where(
    _STEPS <= 0.04045, _STEPS / 12.92, ((_STEPS + 0.055) / 1.055) ** 2.4).astype(np.float32)

# With four threads, a new gain or gamma shows more than twice as fast on a 4K image.
_THREADS = ThreadPoolExecutor(4)

# Red, more opaque where the mask is whiter.
TINT_COLORS: list[int] = [qRgba(255, 60, 60, value * 45 // 100) for value in range(256)]


def readImage(view: View) -> np.ndarray:
    """Return the linear colors of a view, as an array of height x width x 3."""
    import OpenImageIO as oiio
    image = openImage(view.path, view)
    isLinear = image.spec().format.basetype in (oiio.HALF, oiio.FLOAT)
    channels = (0, 1, 2) if image.nchannels >= 3 else (0, 0, 0)
    image = oiio.ImageBufAlgo.channels(image, channels)
    if isLinear:
        return image.get_pixels(oiio.FLOAT)  # pyright: ignore[reportReturnType]
    return SRGB_TO_LINEAR[image.get_pixels(oiio.UINT16)]


def imageToScreen(pixels: np.ndarray, gain: float = 1, gamma: float = 1) -> QImage:
    """Return linear colors as an sRGB image. The gamma comes after the gain, before sRGB.

    The colors given are not changed, so no detail is lost from one setting to the next.
    """
    table = _linearToSrgb(_STEPS ** (1 / gamma))

    def convert(rows: np.ndarray) -> np.ndarray:
        # The first line makes a copy. The next ones reuse it, as new arrays take time.
        values = rows * np.float32(gain)
        np.clip(values, 0, 1, out=values)
        values *= 65535
        values += 0.5
        return table[values.astype(np.uint16)]

    # More parts than threads, so that no thread waits long for a slower one.
    # Among the numbers timed, 32 is a good balance for HD and 4K images.
    parts = _THREADS.map(convert, np.array_split(pixels, 32))
    return _toQImage(np.concatenate(list(parts)), QImage.Format_RGB888)


def maskToMatte(mask: np.ndarray) -> QImage:
    """Return a mask as a gray image."""
    return _toQImage(_toBytes(mask), QImage.Format_Grayscale8)


def maskToTint(mask: np.ndarray) -> QImage:
    """Return a mask as a transparent red image, to draw over the image it belongs to."""
    tint = _toQImage(_toBytes(mask), QImage.Format_Indexed8)
    tint.setColorTable(TINT_COLORS)
    return tint.convertToFormat(QImage.Format_ARGB32_Premultiplied)


def outlineToSvg(outline: np.ndarray, closed: bool = True) -> str:
    """Return the bezier points of an outline as an SVG path, which QML draws."""
    points = outline[:, :2]
    ends = np.roll(outline, -1, axis=0)
    curves = np.hstack([points + outline[:, 4:], ends[:, :2] + ends[:, 2:4], ends[:, :2]])
    if not closed:
        curves = curves[:-1]  # The last one goes back to the first point.
    x, y = points[0]
    return f"M{x:.3f} {y:.3f}" + "".join(
        "C" + " ".join(f"{number:.3f}" for number in curve) for curve in curves) + "Z" * closed


def _linearToSrgb(values: np.ndarray) -> np.ndarray:
    """Return the sRGB colors of linear values, from 0 to 255."""
    return np.round(255 * np.where(
        values <= 0.0031308, values * 12.92, 1.055 * values ** (1 / 2.4) - 0.055)).astype(np.uint8)


def _toBytes(mask: np.ndarray) -> np.ndarray:
    """Return the values of a mask from 0 to 255."""
    return (np.clip(mask, 0, 1) * 255 + 0.5).astype(np.uint8)


def _toQImage(pixels: np.ndarray, imageFormat: QImage.Format) -> QImage:
    """Return a QImage with its own copy of the pixels."""
    pixels = np.ascontiguousarray(pixels)
    height, width = pixels.shape[:2]
    return QImage(pixels.data, width, height, pixels.strides[0], imageFormat).copy()
