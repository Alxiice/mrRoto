"""Tests of the node. They need the libraries of Meshroom, and are skipped without them."""
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

pytest.importorskip("meshroom.core")
pytest.importorskip("pyalicevision")

from mrRoto.Roto import Roto, RotoShapesParam  # noqa: E402
from rotoLib.sequence import View, readMask, writeMask  # noqa: E402
from test_sequence import writeSfmData  # noqa: E402

FRAMES = (1, 2, 3, 4)


@pytest.fixture
def node(tmp_path):
    """A fake node with four images. Each mask has its own value, and the third is missing."""
    masksFolder, output = tmp_path / "masks", tmp_path / "output"
    masksFolder.mkdir()
    output.mkdir()
    for frame in (1, 2, 4):
        writeMask(masksFolder / f"a.{frame}.exr", np.full((48, 64), frame / 4))
    sfmData = writeSfmData(tmp_path / "shot.sfm", [f"a.{frame}.png" for frame in FRAMES])
    paths = {"input": sfmData, "masksFolder": masksFolder, "output": output}
    return SimpleNamespace(**{name: SimpleNamespace(value=str(path))
                              for name, path in paths.items()})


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
    assert compute(node, 0, 2) == {"a.1.exr": 0.25, "a.2.exr": 0.5}
    assert compute(node, 2, 4) == {"a.3.exr": 0, "a.4.exr": 1}  # No mask is black.


def testWithoutAFolderAllTheMasksAreBlack(node):
    node.masksFolder.value = ""
    assert compute(node, 0, 4) == {f"a.{frame}.exr": 0 for frame in FRAMES}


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
