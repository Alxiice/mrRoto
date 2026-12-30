"""Tests of the images and masks of a sequence."""
import json

import pytest

from rotoLib.sequence import loadViews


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
