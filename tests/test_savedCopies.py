"""Tests of the small copies saved on the disk."""
import os
from pathlib import Path

import numpy as np
import pytest
from PySide6.QtGui import QImageReader

from rotoLib.editor import savedCopies
from rotoLib.editor.savedCopies import SavedCopies
from test_display import writeImage


@pytest.fixture
def view(tmp_path):
    """An image of 40 x 24, which goes from black to white."""
    gray = np.linspace(0, 255, 40).astype(np.uint8)
    return writeImage(tmp_path / "image.png", np.tile(gray[:, None], (24, 1, 3)), "uint8")


@pytest.fixture
def made(monkeypatch):
    """The sizes of the copies that are made from the image, and not read from the folder."""
    made, readCopy = [], savedCopies.readCopy

    def countAndRead(view, divider):
        made.append(divider)
        return readCopy(view, divider)

    monkeypatch.setattr(savedCopies, "readCopy", countAndRead)
    return made


def testCopyIsMadeOnlyOnce(view, made, tmp_path):
    folder = tmp_path / "cache" / "copies"
    copies = SavedCopies(folder)
    first = copies.readOrSave(view, 2)
    second = copies.readOrSave(view, 2)
    assert made == [2]
    assert (second.shape, second.dtype) == (first.shape, first.dtype) == ((12, 20, 3), np.uint8)
    assert abs(second.astype(int) - first).max() < 6  # It is a JPG.
    assert copies.readOrSave(view, 4).shape == (6, 10, 3)
    assert made == [2, 4]
    assert len(list(folder.iterdir())) == 2


def testImageThatChangesGetsAnotherCopy(view, made, tmp_path):
    SavedCopies(tmp_path / "copies").readOrSave(view, 2)
    writeImage(view.path, np.full((24, 40, 3), 200, np.uint8), "uint8")
    os.utime(view.path, (1, 1))
    assert (SavedCopies(tmp_path / "copies").readOrSave(view, 2) == 200).all()
    assert made == [2, 2]


def testColorsOfTheEdgesAreKept(tmp_path):
    pixels = np.zeros((9, 14, 3), np.uint8)  # Qt adds bytes at the end of the rows of this width.
    pixels[:, :7, 0] = pixels[:, 7:, 2] = 255
    view = writeImage(tmp_path / "image.png", pixels, "uint8")
    for _ in range(2):
        copy = SavedCopies(tmp_path / "copies").readOrSave(view, 1)
        assert abs(copy.astype(int) - pixels).max() < 6


@pytest.mark.parametrize("keep", [lambda content: b"not an image", lambda content: content[:-9]])
def testDamagedCopyIsMadeAgain(view, made, tmp_path, keep):
    first = SavedCopies(tmp_path / "copies").readOrSave(view, 2)
    path, = (tmp_path / "copies").iterdir()
    path.write_bytes(keep(path.read_bytes()))
    assert (SavedCopies(tmp_path / "copies").readOrSave(view, 2) == first).all()
    SavedCopies(tmp_path / "copies").readOrSave(view, 2)
    assert made == [2, 2]


def testFullDiskLeavesNoFile(view, tmp_path, monkeypatch):
    def writeHalf(path, content):
        with path.open("wb") as file:
            file.write(content[:len(content) // 2])
        raise OSError("No space left on device")

    monkeypatch.setattr(Path, "write_bytes", writeHalf)
    assert SavedCopies(tmp_path / "copies").readOrSave(view, 2).shape == (12, 20, 3)
    assert list((tmp_path / "copies").iterdir()) == []


def testCopyIsReturnedWhenItCannotBeSaved(view, made, tmp_path):
    (tmp_path / "file").touch()  # A folder cannot be made there.
    for _ in range(2):
        assert SavedCopies(tmp_path / "file" / "copies").readOrSave(view, 2).shape == (12, 20, 3)
    assert made == [2, 2]


def getSize(folder):
    return sum(path.stat().st_size for path in folder.iterdir())


def testCopiesUnusedForTheLongestTimeAreDeleted(view, tmp_path):
    folder = tmp_path / "copies"
    copies = SavedCopies(folder)  # The folder is not there yet.
    assert copies.size == 0
    for divider in (1, 2, 4):
        copies.readOrSave(view, divider)
    sizes = {path.stat().st_size: path for path in folder.iterdir()}
    for index, (_, path) in enumerate(sorted(sizes.items(), reverse=True)):
        os.utime(path, (index, index))  # The largest one is the oldest.
    copies.readOrSave(view, 1)  # It is used now.
    assert SavedCopies(folder).size == copies.size == sum(sizes)
    assert SavedCopies(folder, max(sizes) + min(sizes)).size == max(sizes) + min(sizes)
    assert {path.stat().st_size for path in folder.iterdir()} == {max(sizes), min(sizes)}


def testFolderStaysUnderItsLimit(view, made, tmp_path):
    folder = tmp_path / "copies"
    copies = SavedCopies(folder)
    copies.readOrSave(view, 2)
    copies.maxSize = copies.size * 3
    for date in range(1, 9):
        os.utime(view.path, (date, date))  # The image changes, so it gets another copy.
        copies.readOrSave(view, 2)
        assert 0 < copies.size == getSize(folder) <= copies.maxSize
    copies.readOrSave(view, 2)
    assert made == [2] * 9  # The last one is still there.


def testSizeOfACopySavedTwiceCountsOnce(view, tmp_path, monkeypatch):
    """The window and a thread can make the same copy at the same time."""
    copies = SavedCopies(tmp_path / "copies")
    copies.readOrSave(view, 2)

    def fail(path):
        raise OSError

    monkeypatch.setattr(savedCopies, "_readSaved", fail)
    copies.readOrSave(view, 2)
    assert copies.size == getSize(tmp_path / "copies")


def testFileThatCannotBeDeletedDoesNotStopTheCleaning(view, tmp_path, monkeypatch):
    for divider in (1, 2, 4):
        SavedCopies(tmp_path / "copies").readOrSave(view, divider)
    kept, *_ = (tmp_path / "copies").iterdir()
    unlink = Path.unlink

    def unlinkOthers(path):
        if path == kept:
            raise PermissionError
        unlink(path)

    monkeypatch.setattr(Path, "unlink", unlinkOthers)
    assert SavedCopies(tmp_path / "copies", 0).size == kept.stat().st_size
    assert list((tmp_path / "copies").iterdir()) == [kept]


def testVeryLargeCopiesAreRead(made, tmp_path):
    """Qt has a limit in MB. Here, it is lowered instead of making a very large image."""
    view = writeImage(tmp_path / "image.png", np.zeros((700, 700, 3), np.uint8), "uint8")
    QImageReader.setAllocationLimit(1)
    copies = SavedCopies(tmp_path / "copies")
    copies.readOrSave(view, 1)
    copies.readOrSave(view, 1)
    assert made == [1]
