"""Tests of what the screen shows."""
from pathlib import Path

import numpy as np
import pytest

from rotoLib.editor.display import (imageToScreen, maskToMatte, maskToTint, outlineToSvg,
                                    readImage)
from rotoLib.sequence import View


def writeImage(path, pixels, pixelType):
    """Write an image and return its view."""
    oiio = pytest.importorskip("OpenImageIO")
    assert oiio.ImageBuf(pixels).write(str(path), pixelType)
    height, width = pixels.shape[:2]
    return View(viewId=1, frame=1, path=Path(path), width=width, height=height)


def testImageIsShownWithItsOwnColors(tmp_path):
    levels = np.arange(256, dtype=np.uint8).reshape(16, 16, 1)
    pixels = np.concatenate([levels, levels[::-1], 255 - levels], axis=2)
    screen = imageToScreen(readImage(writeImage(tmp_path / "image.png", pixels, "uint8")))
    shown = [screen.pixelColor(x, y).getRgb()[:3]  # pyright: ignore[reportIndexIssue]
             for y in range(16) for x in range(16)]
    assert (np.array(shown).reshape(16, 16, 3) == pixels).all()


def testLinearImageGetsTheGainTheGammaAndTheSrgbCurve(tmp_path):
    pixels = np.full((4, 6, 1), 0.25, np.float32)
    image = readImage(writeImage(tmp_path / "image.exr", pixels, "half"))
    assert image.shape == (4, 6, 3)
    assert imageToScreen(image).pixelColor(5, 3).getRgb() == (137, 137, 137, 255)
    assert imageToScreen(image, gain=2).pixelColor(5, 3).getRgb() == (188, 188, 188, 255)
    assert imageToScreen(image, gain=8).pixelColor(5, 3).getRgb() == (255, 255, 255, 255)
    # 0.25 becomes 0.5 with the gamma. With the gain before it, 0.125 becomes 0.354.
    assert imageToScreen(image, gamma=2).pixelColor(5, 3).getRgb() == (188, 188, 188, 255)
    assert imageToScreen(image, 0.5, 2).pixelColor(5, 3).getRgb() == (160, 160, 160, 255)


def testChangingTheSettingsLosesNoDetail():
    pixels = np.random.default_rng(0).uniform(-0.1, 1.5, (70, 50, 3)).astype(np.float32)
    original, first = pixels.copy(), imageToScreen(pixels)
    for gain, gamma in ((0, 1), (1000, 1), (1, 0.01), (0.3, 2.2), (1 / 3, 1)):
        imageToScreen(pixels, gain, gamma)
    assert (pixels == original).all()
    assert imageToScreen(pixels) == first


def testMaskIsShownInGrayOrInRed():
    mask = np.array([[0, 0.5, 1]], np.float32)
    matte, tint = maskToMatte(mask), maskToTint(mask)
    assert [matte.pixelColor(x, 0).red() for x in range(3)] == [0, 128, 255]
    assert [tint.pixelColor(x, 0).alpha() for x in range(3)] == [0, 57, 114]
    assert tint.pixelColor(2, 0).red() == 255


def testOutlineAsSvg():
    outline = np.array([[10, 0, 0, 0, 2, 1], [20, 0.5, -3, 0, 0, 0], [15, 30, 0, 0, 0, 0]])
    assert outlineToSvg(outline) == (
        "M10.000 0.000C12.000 1.000 17.000 0.500 20.000 0.500"
        "C20.000 0.500 15.000 30.000 15.000 30.000C15.000 30.000 10.000 0.000 10.000 0.000Z")
