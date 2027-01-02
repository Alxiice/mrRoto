"""Tests of the node. They need the libraries of Meshroom, and are skipped without them."""
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

pytest.importorskip("meshroom.core")
pytest.importorskip("pyalicevision")

from mrRoto.Roto import Roto, RotoShapesParam, countViews  # noqa: E402
from rotoLib.sequence import View, loadViews, readMask, writeMask  # noqa: E402
from rotoLib.shapes import RotoData, toJson  # noqa: E402
from test_launcher import FakeAttribute  # noqa: E402
from test_rasterizer import makeBox  # noqa: E402
from test_sequence import writeSfmData  # noqa: E402

FRAMES = (1, 2, 3, 4)


@pytest.fixture
def node(tmp_path):
    """A fake node with four images. The first mask is dark gray, and the third is missing."""
    masksFolder, output = tmp_path / "masks", tmp_path / "output"
    masksFolder.mkdir()
    output.mkdir()
    for frame in (1, 2, 4):
        writeMask(masksFolder / f"a.{frame}.exr", np.full((48, 64), frame / 4))
    sfmData = writeSfmData(tmp_path / "shot.sfm", [f"a.{frame}.png" for frame in FRAMES])
    values = {"input": sfmData, "masksFolder": masksFolder, "shapes": "", "output": output}
    attributes = {name: FakeAttribute(str(value)) for name, value in values.items()}
    return SimpleNamespace(**attributes, outputType=FakeAttribute("binary"),
                           maskInvert=FakeAttribute(False),
                           keepFilename=FakeAttribute(True), extensionOut=FakeAttribute("exr"),
                           masks=FakeAttribute(None))


def compute(node, start, end):
    """Compute a chunk, and return the value of each mask it writes, by file name."""
    chunk = SimpleNamespace(node=node, range=SimpleNamespace(start=start, end=end))
    Roto.processChunk(None, chunk)
    written = {}
    for path in Path(node.output.value).iterdir():
        mask = readMask(path, View(viewId=0, frame=0, path=path, width=64, height=48))
        assert (mask == mask[0, 0]).all()
        written[path.name] = mask[0, 0]
        path.unlink()  # The next chunk must not count it.
    return written


def testEachChunkWritesItsOwnMasks(node):
    assert compute(node, 0, 2) == {"a.1.exr": 0, "a.2.exr": 1}  # 25% is black, 50% is white.
    assert compute(node, 2, 4) == {"a.3.exr": 0, "a.4.exr": 1}  # No mask is black.


def testVariablesOfThePathsAreReplaced(node, tmp_path, monkeypatch):
    monkeypatch.setenv("ASSETS", str(tmp_path))
    node.input.value, node.masksFolder.value = "${ASSETS}/shot.sfm", "${ASSETS}/masks"
    assert countViews(node) == 4
    assert compute(node, 0, 2) == {"a.1.exr": 0, "a.2.exr": 1}


def testWithoutAFolderAllTheMasksAreBlack(node):
    node.masksFolder.value = ""
    assert compute(node, 0, 4) == {f"a.{frame}.exr": 0 for frame in FRAMES}


def testShapesChangeTheMasksOfTheirFrames(node):
    data = RotoData(shapes=[makeBox(0, 0, 64, 48, range=(3, 3)),
                            makeBox(0, 0, 64, 48, range=(4, 9), operation="subtract")])
    node.shapes.value = toJson(data)
    assert compute(node, 0, 4) == {"a.1.exr": 0, "a.2.exr": 1, "a.3.exr": 1, "a.4.exr": 0}


def testSoftAndInvertedMasks(node):
    node.outputType.value = "soft"
    assert compute(node, 0, 2) == {"a.1.exr": 0.25, "a.2.exr": 0.5}
    node.maskInvert.value = True
    assert compute(node, 0, 2) == {"a.1.exr": 0.75, "a.2.exr": 0.5}


def testNamesAndFormatOfTheMasks(node):
    for extension, written in (("exr", "exr"), ("jpg", "jpg"), ("match images", "png")):
        node.extensionOut.value = extension
        assert compute(node, 0, 2) == {f"a.1.{written}": 0, f"a.2.{written}": 1}
        assert node.masks.value == f"{node.output.value}/<FILESTEM>.{written}"
    node.keepFilename.value = False
    views = loadViews(node.input.value)
    assert compute(node, 0, 2) == {f"{views[0].viewId}.png": 0, f"{views[1].viewId}.png": 1}
    assert node.masks.value == f"{node.output.value}/<VIEW_ID>.png"


def testIncomingMaskThatIsTurnedOffIsNotRead(node):
    writeMask(Path(node.masksFolder.value, "a.1.exr"), np.ones((10, 10)))  # The wrong size.
    node.shapes.value = toJson(RotoData(False, [makeBox(0, 0, 64, 48, range=(2, 2))]))
    assert compute(node, 0, 2) == {"a.1.exr": 0, "a.2.exr": 1}
    node.masksFolder.value += "_missing"
    assert compute(node, 0, 2) == {"a.1.exr": 0, "a.2.exr": 1}


def testSequenceThatTheShapesCannotFollowIsRefused(node, tmp_path):
    node.input.value = str(writeSfmData(tmp_path / "other.sfm", ["a.1.png", "b.1.png"]))
    with pytest.raises(ValueError, match="2 images have the frame number 1"):
        compute(node, 0, 2)


def testMissingMasksFolderStopsTheNode(node):
    node.masksFolder.value += "_missing"
    with pytest.raises(FileNotFoundError, match="does not exist"):
        compute(node, 0, 4)


def testShapesCutByTheTextFieldAreRefused():
    param = RotoShapesParam(name="shapes", label="", description="", value="")
    text = json.dumps({"values": [1234.5678] * 20000})
    assert param.validateValue(text) == text
    assert param.validateValue("") == ""
    with pytest.raises(ValueError):
        param.validateValue(text[:32767])
