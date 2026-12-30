"""Tests of the node. They need Meshroom in PYTHONPATH, and are skipped without it."""
import json

import pytest

pytest.importorskip("meshroom.core")
pytest.importorskip("pyalicevision")

from mrRoto.Roto import RotoShapesParam  # noqa: E402


def testShapesCutByTheTextFieldAreRefused():
    param = RotoShapesParam(name="shapes", label="", description="", value="")
    text = json.dumps({"values": [1234.5678] * 20000})
    assert param.validateValue(text) == text
    assert param.validateValue("") == ""
    with pytest.raises(ValueError):
        param.validateValue(text[:32767])
