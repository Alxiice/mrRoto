"""Tests of the images and masks of a sequence."""
import json
from pathlib import Path

import numpy as np
import pytest

from rotoLib.sequence import View, findMask, loadViews, readMask, writeMask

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


def testMaskIsFoundByViewIdThenByImageName(tmp_path):
    assert findMask(tmp_path, VIEW) is None
    byName = tmp_path / "a.0009.png"
    byName.touch()
    assert findMask(tmp_path, VIEW) == byName
    byViewId = tmp_path / "501.exr"
    byViewId.touch()
    assert findMask(tmp_path, VIEW) == byViewId


def testWrittenMaskIsReadBack(tmp_path):
    pytest.importorskip("OpenImageIO")
    mask = np.zeros((48, 64), np.float32)
    mask[10:20, 30:40] = 1
    mask[20, 30] = 0.5
    writeMask(tmp_path / "mask.exr", mask)
    assert (readMask(tmp_path / "mask.exr", VIEW) == mask).all()


def testMaskOfAnotherSizeIsRefused(tmp_path):
    pytest.importorskip("OpenImageIO")
    writeMask(tmp_path / "mask.exr", np.zeros((24, 32)))
    with pytest.raises(ValueError, match="is 32 x 24, but its image is 64 x 48"):
        readMask(tmp_path / "mask.exr", VIEW)


def testUnreadableMaskIsRefused(tmp_path):
    pytest.importorskip("OpenImageIO")
    (tmp_path / "mask.exr").write_text("not an image")
    with pytest.raises(OSError, match="Cannot read the mask"):
        readMask(tmp_path / "mask.exr", VIEW)
