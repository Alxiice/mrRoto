"""Tests of the images kept in memory."""
from threading import Event
from time import sleep

import numpy as np
import pytest
from PySide6.QtCore import QCoreApplication
from PySide6.QtTest import QTest

from rotoLib.editor import frameCache
from rotoLib.editor.frameCache import FrameCache
from rotoLib.sequence import View

FRAMES = range(1, 11)


def waitFor(isDone):
    """Let the threads work until something is done.

    QTest.qWait would slow them down, as it does not let Python run other threads.
    """
    for _ in range(1000):
        QCoreApplication.processEvents()
        if isDone():
            return
        sleep(0.005)
    raise TimeoutError


@pytest.fixture
def reads(app, monkeypatch):
    """What the cache reads, in order: a frame, and "full" or "copy". The images are not files.

    Only one thread works, so that the order is always the same.
    """
    reads = []

    def read(name, view):
        reads.append((view.frame, name))
        return np.zeros((2, 2, 3))

    monkeypatch.setattr(frameCache, "THREAD_COUNT", 1)
    monkeypatch.setattr(frameCache, "readImage", lambda view: read("full", view))
    monkeypatch.setattr(frameCache, "readCopy", lambda view: read("copy", view))
    return reads


def makeCache(tmp_path):
    return FrameCache({frame: View(frame, frame, tmp_path / str(frame), 4, 4)
                       for frame in FRAMES})


def testCopiesAreReadFromTheCurrentFrameOutwards(reads, tmp_path):
    cache = makeCache(tmp_path)
    cache.goTo(4)
    waitFor(lambda: len(reads) == 11)
    assert reads[0] == (4, "full")  # At once, as there is nothing to show yet.
    assert [frame for frame, name in reads if name == "copy"] == [4, 3, 5, 2, 6, 1, 7, 8, 9, 10]


def testFullImageGoesBeforeTheOtherCopies(reads, tmp_path):
    cache = makeCache(tmp_path)
    cache.goTo(1)
    waitFor(lambda: (2, "copy") in reads)
    count = len(reads)
    cache.goTo(2)
    waitFor(lambda: len(reads) == 12)
    assert (2, "full") in reads[count:count + 2]  # After the copy that was already being read.
    cache.goTo(1)
    QTest.qWait(50)
    assert len(reads) == 12  # The last full images stay in memory.


def testMemoryIsLimited(reads, tmp_path, monkeypatch):
    monkeypatch.setattr(frameCache, "COPY_MEMORY", 3 * 13)
    monkeypatch.setattr(frameCache, "IMAGE_MEMORY", 2 * 192)
    cache = makeCache(tmp_path)
    cache.goTo(1)
    waitFor(lambda: len(reads) == 4)
    cache.goTo(9)
    waitFor(lambda: set(cache._copies) == {8, 9, 10})
    count = len(reads)
    QTest.qWait(50)
    assert len(reads) == count  # It does not drop copies to read them again.
    cache.goTo(5)
    waitFor(lambda: set(cache._copies) == {4, 5, 6})
    assert list(cache._images) == [9, 5]


def testUnreadableImageIsReadAgainOnlyWhenItIsShown(app, tmp_path, monkeypatch):
    missing = []

    def read(view):
        missing.append(view.frame)
        raise OSError(f"no image {view.frame}")

    monkeypatch.setattr(frameCache, "readImage", read)
    monkeypatch.setattr(frameCache, "readCopy", read)
    cache = makeCache(tmp_path)
    cache.goTo(1)
    assert cache.getImage(1) is None and cache.getProblem(1) == "no image 1"
    waitFor(lambda: cache.getProblem(10))
    QTest.qWait(50)
    assert sorted(missing) == list(FRAMES)
    monkeypatch.setattr(frameCache, "readImage", lambda view: np.zeros((4, 4, 3)))
    cache.goTo(3)
    assert cache.getImage(3) is not None and cache.getProblem(3) == ""


def testImagesAreReadAgainOnDemand(app, tmp_path, monkeypatch):
    """A file that is being read at this moment may be the old one."""
    value, isRead = 1, Event()

    def readSlowly(view):
        image = np.full((4, 4, 3), value)
        assert image.max() == 2 or isRead.wait(5)
        return image

    monkeypatch.setattr(frameCache, "readImage", readSlowly)
    monkeypatch.setattr(frameCache, "readCopy", readSlowly)
    cache = makeCache(tmp_path)
    cache._startJobs()
    value = 2
    cache.clear()
    cache.goTo(1)
    isRead.set()
    waitFor(lambda: not cache._jobs)
    assert len(cache._copies) == len(FRAMES)
    assert all(image.max() == 2 for image in (*cache._images.values(), *cache._copies.values()))


def testCopyIsShownWhileTheFullImageIsRead(app, tmp_path, monkeypatch):
    isRead = Event()
    copy, full = np.zeros((2, 2, 3)), np.zeros((4, 4, 3))

    def readSlowly(view):
        assert view.frame == 1 or isRead.wait(5)
        return full

    monkeypatch.setattr(frameCache, "readImage", readSlowly)
    monkeypatch.setattr(frameCache, "readCopy", lambda view: copy)
    cache, ready = makeCache(tmp_path), []
    cache.imageRead.connect(ready.append)
    cache.goTo(1)
    waitFor(lambda: 2 in cache._copies)
    cache.goTo(2)
    assert cache.getImage(2) is copy
    isRead.set()
    waitFor(lambda: 2 in ready)
    assert cache.getImage(2) is full
