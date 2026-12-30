"""Tests of what the screen shows."""
from pathlib import Path

import numpy as np
import pytest

from rotoLib.editor.display import imageToScreen, maskToMatte, maskToTint, readImage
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
    shown = [screen.pixelColor(x, y).getRgb()[:3] for y in range(16) for x in range(16)]
    assert (np.array(shown).reshape(16, 16, 3) == pixels).all()


def testLinearImageGetsTheSrgbCurveAndTheExposure(tmp_path):
    pixels = np.full((4, 6, 1), 0.25, np.float32)
    image = readImage(writeImage(tmp_path / "image.exr", pixels, "half"))
    assert image.shape == (4, 6, 3)
    assert imageToScreen(image).pixelColor(5, 3).getRgb() == (137, 137, 137, 255)
    assert imageToScreen(image, exposure=1).pixelColor(5, 3).getRgb() == (188, 188, 188, 255)
    assert imageToScreen(image, exposure=3).pixelColor(5, 3).getRgb() == (255, 255, 255, 255)


def testMaskIsShownInGrayOrInRed():
    mask = np.array([[0, 0.5, 1]], np.float32)
    matte, tint = maskToMatte(mask), maskToTint(mask)
    assert [matte.pixelColor(x, 0).red() for x in range(3)] == [0, 128, 255]
    assert [tint.pixelColor(x, 0).alpha() for x in range(3)] == [0, 57, 114]
    assert tint.pixelColor(2, 0).red() == 255
