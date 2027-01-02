"""Tests of the images and masks of a sequence."""
import json
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from rotoLib.sequence import (NO_FRAME, View, checkSequence, findMasks, getMaskExtension,
                              loadViews, openImage, readMask, writeMask, writeProxy)

EXAMPLE = Path(__file__).parents[1] / "examples" / "sailboat"
VIEW = View(viewId=501, frame=9, path=Path("/shot/a.0009.png"), width=64, height=48)


def writeSfmData(path, imageNames):
    """Write an SfMData file with one view per image, in the given order."""
    views = [{"viewId": str(500 + index), "frameId": name.split(".")[1], "path": f"/shot/{name}",
              "width": "64", "height": "48"} for index, name in enumerate(imageNames)]
    path.write_text(json.dumps({"version": ["1", "2", "13"], "views": views}))
    return path


def testViewsFollowTheFrames(tmp_path):
    pytest.importorskip("pyalicevision")
    views = loadViews(writeSfmData(tmp_path / "shot.sfm", ["a.10.exr", "a.9.exr"]))
    assert [(view.frame, view.viewId) for view in views] == [(9, 501), (10, 500)]
    assert (views[0].path.name, views[0].width, views[0].height) == ("a.9.exr", 64, 48)


def testImagesWithTheSameNameAreRefused(tmp_path):
    pytest.importorskip("pyalicevision")
    path = writeSfmData(tmp_path / "shot.sfm", ["left/a.1.exr", "right/a.1.exr"])
    with pytest.raises(ValueError, match="2 images are named 'a.1'"):
        loadViews(path)


def testEmptySfmDataHasNoViews(tmp_path):
    pytest.importorskip("pyalicevision")
    assert loadViews(writeSfmData(tmp_path / "shot.sfm", [])) == []


def testMissingSfmDataIsRefused(tmp_path):
    pytest.importorskip("pyalicevision")
    with pytest.raises(FileNotFoundError, match="does not exist"):
        loadViews(tmp_path / "shot.sfm")


def testSequenceNeedsOneImagePerFrameAndOneSize():
    checkSequence([VIEW, replace(VIEW, frame=10)])
    with pytest.raises(ValueError, match="no images"):
        checkSequence([])
    with pytest.raises(ValueError, match="no frame number, such as 'a.0009.png'"):
        checkSequence([VIEW, replace(VIEW, frame=NO_FRAME)])
    with pytest.raises(ValueError, match="2 images have the frame number 9"):
        checkSequence([VIEW, VIEW])
    with pytest.raises(ValueError, match="different sizes: 64 x 48, 128 x 48"):
        checkSequence([VIEW, replace(VIEW, frame=10, width=128)])


def testMaskIsFoundByViewIdThenByImageName(tmp_path):
    (tmp_path / "501.exr").mkdir()  # A folder is not a mask.
    views = [VIEW, replace(VIEW, viewId=502, frame=10, path=Path("/shot/a.0010.png"))]
    assert findMasks(tmp_path, views) == {}
    # Each of these files goes before the previous ones.
    for name in ("a.0009.jpg", "a.0009.png", "501.jpg", "501.png"):
        (tmp_path / name).touch()
        assert findMasks(tmp_path, views) == {9: tmp_path / name}
    (tmp_path / "a.0010.exr").touch()
    assert findMasks(tmp_path, views) == {9: tmp_path / "501.png", 10: tmp_path / "a.0010.exr"}


@pytest.mark.skipif(sys.platform != "win32", reason="The case matters on the other systems")
def testCaseOfTheNamesDoesNotMatterOnWindows(tmp_path):
    (tmp_path / "A.0009.PNG").touch()
    assert findMasks(tmp_path, [VIEW]) == {9: tmp_path / "A.0009.PNG"}


@pytest.mark.parametrize("name, step", [("mask.exr", 0), ("mask.png", 1 / 255),
                                        ("mask.jpg", 3 / 255)])
def testWrittenMaskIsReadBack(tmp_path, name, step):
    pytest.importorskip("OpenImageIO")
    mask = np.zeros((48, 64), np.float32)
    mask[10:20, 30:40] = 1
    mask[20, 30] = 0.5
    writeMask(tmp_path / name, mask)
    assert readMask(tmp_path / name, VIEW) == pytest.approx(mask, abs=step)


@pytest.mark.parametrize("image, extension", [
    ("a.1.exr", ".exr"), ("a.1.png", ".png"), ("a.1.JPG", ".jpg"), ("a.1.tif", ".jpg")])
def testMaskExtensionIsTheOneOfTheImages(image, extension):
    assert getMaskExtension([replace(VIEW, path=Path(image))]) == extension


def testQualityOfAProxyChangesItsSize(tmp_path):
    pytest.importorskip("OpenImageIO")
    mask = np.random.default_rng(1).random((48, 64), np.float32)
    for quality in (20, 90):
        writeProxy(tmp_path / f"{quality}.jpg", mask, 2, quality)
    assert (tmp_path / "90.jpg").stat().st_size > 1.5 * (tmp_path / "20.jpg").stat().st_size


def testMaskOfAnotherSizeIsRefused(tmp_path):
    pytest.importorskip("OpenImageIO")
    writeMask(tmp_path / "mask.exr", np.zeros((24, 32)))
    with pytest.raises(ValueError, match="is 32 x 24, but the SfMData says 64 x 48"):
        readMask(tmp_path / "mask.exr", VIEW)


def testUnreadableMaskIsRefused(tmp_path):
    pytest.importorskip("OpenImageIO")
    (tmp_path / "mask.exr").write_text("not an image")
    with pytest.raises(OSError, match="Cannot read"):
        readMask(tmp_path / "mask.exr", VIEW)


def testExampleHasItsMistakes():
    """The sail is missing on ten frames, so the masks are smaller."""
    pytest.importorskip("OpenImageIO")
    views = [View(frame, frame, EXAMPLE / "images" / f"sailboat.{frame}.png", 1920, 1080)
             for frame in range(1001, 1031)]
    for view in views:
        openImage(view.path, view)
    masks = EXAMPLE / "masks"
    areas = {view.frame: readMask(masks / view.path.name, view).sum() for view in views}
    limit = (min(areas.values()) + max(areas.values())) / 2
    assert [frame for frame in areas if areas[frame] < limit] == list(range(1011, 1021))
