"""Tests of the link with Meshroom."""
import json

import numpy as np
import pytest

from rotoLib.curves import Curve, Key
from rotoLib.editor.session import Session
from rotoLib.shapes import Shape, fromJson


@pytest.fixture
def path(tmp_path):
    """A session file without shapes."""
    path = tmp_path / "session.json"
    path.write_text(json.dumps({"nodeName": "Roto_1", "nodeLabel": "Roto", "shapes": "",
                                "scene": "", "sfmData": "/shot.sfm", "masksFolder": "/masks"}))
    return path


def testSaveWritesTheShapesInTheFile(path, capsys):
    session = Session(path)
    session.data.shapes.append(Shape("arm", Curve({1: Key(np.zeros((3, 6)))})))
    session.save()
    assert capsys.readouterr().out == "saved\n"
    content = json.loads(path.read_text())
    assert [shape.name for shape in fromJson(content["shapes"]).shapes] == ["arm"]
    assert content["masksFolder"] == "/masks"


def testSaveWorksAfterAFailedOne(path):
    session = Session(path)
    path.write_text("")  # What a full disk can leave.
    session.save()
    assert json.loads(path.read_text())["masksFolder"] == "/masks"


def testInvalidShapesAreRefused(path):
    path.write_text(path.read_text().replace('"shapes": ""', '"shapes": "{}"'))
    with pytest.raises(ValueError, match="Invalid shapes"):
        Session(path)
