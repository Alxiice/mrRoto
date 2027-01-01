"""Tests of the start of the package."""
import importlib
import sys

import rotoLib


def testLibrariesOfMeshroomComeLast(monkeypatch):
    paths = list(sys.path)
    monkeypatch.setattr(sys, "path", list(paths))
    monkeypatch.delenv("MESHROOM_FROZEN_LIB_PATH", raising=False)
    importlib.reload(rotoLib)  # Meshroom runs from its sources.
    assert sys.path == paths
    monkeypatch.setenv("MESHROOM_FROZEN_LIB_PATH", "lib")
    importlib.reload(rotoLib)
    assert sys.path == [*paths, "lib"]
