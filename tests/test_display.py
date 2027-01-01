"""Tests of what the screen shows."""
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from rotoLib.editor.display import (SRGB_TO_LINEAR, imageToScreen, maskToMatte, maskToTint,
                                    outlineToSvg, readCopy, readImage, readMaskCopy)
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


def testCopyIsHalfAsLargeWithTheSameColors(tmp_path):
    pixels = np.zeros((5, 7, 3), np.uint8)
    pixels[:4, :6] = np.arange(6)[:, None] // 2 * 100 + 7  # Each pair of columns has its gray.
    copy = readCopy(writeImage(tmp_path / "image.png", pixels, "uint8"))
    assert (copy.shape, copy.dtype) == ((3, 4, 3), np.uint8)
    pixels = pixels[:4, :6]
    copy = readCopy(writeImage(tmp_path / "even.png", np.ascontiguousarray(pixels), "uint8"))
    assert copy[:, :, 0].tolist() == [[7, 107, 207]] * 2
    linear = np.full((4, 6, 1), 0.25, np.float32)
    copy = readCopy(writeImage(tmp_path / "image.exr", linear, "half"))
    assert (copy == 137).all() and copy.shape == (2, 3, 3)


def testCopyOfAnImageWithOverscanKeepsItsStoredPixels(tmp_path):
    oiio = pytest.importorskip("OpenImageIO")
    pixels = np.random.default_rng(0).uniform(0, 1, (6, 8, 1)).astype(np.float32).repeat(3, 2)
    view = writeImage(tmp_path / "normal.exr", pixels, "float")
    image = oiio.ImageBuf(pixels)
    image.set_origin(-1, -1)
    image.set_full(0, 6, 0, 4, 0, 1)
    assert image.write(str(tmp_path / "overscan.exr"), "float")
    overscan = replace(view, path=tmp_path / "overscan.exr")
    assert (readImage(overscan) == readImage(view)).all()
    assert (readCopy(overscan) == readCopy(view)).all()


def testCopyHasTheChosenSize(tmp_path):
    view = writeImage(tmp_path / "image.png", np.full((9, 13, 3), 90, np.uint8), "uint8")
    for divider, shape in ((1, (9, 13, 3)), (2, (5, 7, 3)), (4, (3, 4, 3))):
        copy = readCopy(view, divider)
        assert copy.shape == shape and (copy == 90).all()
        assert (readMaskCopy(view.path, view, divider) == copy[:, :, 0]).all()


def testCopyGetsTheGainAndTheGamma():
    copy = np.arange(256, dtype=np.uint8).repeat(3).reshape(16, 16, 3)
    full = SRGB_TO_LINEAR[copy.astype(np.uint16) * 257]
    for gain, gamma in ((1, 1), (0, 1), (2, 1), (1, 2.2), (0.3, 0.5)):
        assert imageToScreen(copy, gain, gamma) == imageToScreen(full, gain, gamma)
