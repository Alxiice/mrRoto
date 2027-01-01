"""Tests of the images kept in memory."""
from pathlib import Path
from threading import Event, current_thread, main_thread
from time import sleep

import numpy as np
import pytest
from PySide6.QtCore import QCoreApplication

from rotoLib.editor import frameCache, savedCopies
from rotoLib.editor.frameCache import FrameCache
from rotoLib.editor.savedCopies import SavedCopies
from rotoLib.rasterizer import drawMask
from rotoLib.sequence import View, writeMask
from rotoLib.shapes import RotoData
from test_rasterizer import makeBox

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
    """What the cache makes, in order: a frame, and "full", "copy" or "mask". Nothing is a file.

    Only one thread works, so that the order is always the same.
    """
    reads = []

    def read(name, view):
        reads.append((view.frame, name))
        return np.zeros((2, 2, 3))

    def draw(data, frame, incoming, scale):
        reads.append((frame, "mask"))
        return drawMask(data, frame, incoming, scale)

    monkeypatch.setattr(frameCache, "THREAD_COUNT", 1)
    monkeypatch.setattr(frameCache, "readImage", lambda view: read("full", view))
    monkeypatch.setattr(frameCache, "readCopy", lambda view, divider: read("copy", view))
    monkeypatch.setattr(frameCache, "drawMask", draw)
    return reads


def makeCache(tmp_path, data=RotoData()):
    return FrameCache({frame: View(frame, frame, tmp_path / str(frame), 4, 4)
                       for frame in FRAMES}, {}, data)


def getFrames(reads, name):
    """Return the frames where the cache made something, in order."""
    return [frame for frame, other in reads if other == name]


def waitForJobs(cache):
    waitFor(lambda: not cache._jobs)


def testCopiesAreMadeFromTheCurrentFrameOutwards(reads, tmp_path):
    cache = makeCache(tmp_path)
    cache.goTo(4)
    waitForJobs(cache)
    assert reads[0] == (4, "full")  # At once, as there is nothing to show yet.
    order = [4, 3, 5, 2, 6, 1, 7, 8, 9, 10]
    assert getFrames(reads, "copy") == getFrames(reads, "mask") == order
    assert cache.findReadyFrames() == set(FRAMES) and cache.findUpdatedFrames() == set()


def testFullImageGoesBeforeTheOtherCopies(reads, tmp_path):
    cache = makeCache(tmp_path)
    cache.goTo(1)
    waitFor(lambda: (2, "copy") in reads)
    count = len(reads)
    cache.goTo(2)
    waitForJobs(cache)
    assert (2, "full") in reads[count:count + 2]  # After the job that had already started.
    count = len(reads)
    cache.goTo(1)
    waitForJobs(cache)
    assert len(reads) == count  # The last full images stay in memory.


def testMemoryIsLimited(reads, tmp_path, monkeypatch):
    monkeypatch.setattr(frameCache, "COPY_MEMORY", 3 * 20)
    monkeypatch.setattr(frameCache, "IMAGE_MEMORY", 2 * 96)
    cache = makeCache(tmp_path)
    for frame, kept in ((1, {1, 2, 3}), (9, {8, 9, 10}), (5, {4, 5, 6})):
        cache.goTo(frame)
        waitForJobs(cache)  # It does not drop copies to make them again.
        assert cache.findReadyFrames() == set(cache._copies) == kept
    assert list(cache._images) == [9, 5]
    cache.setPlaying(True)
    cache.goTo(9)
    waitForJobs(cache)
    assert cache.findReadyFrames() == {1, 9, 10}  # Those that come next, as the playback loops.


def testPlaybackOnlyNeedsTheCopies(reads, tmp_path):
    cache = makeCache(tmp_path)
    cache.setPlaying(True)
    cache.goTo(9)
    assert reads[:2] == [(9, "copy"), (9, "mask")]  # At once.
    copy, mask = cache.getPlayed() or pytest.fail()
    assert mask.shape == copy.incoming.shape == copy.image.shape[:2]
    waitForJobs(cache)
    assert getFrames(reads, "copy") == [9, 10, 1, 2, 3, 4, 5, 6, 7, 8]
    assert getFrames(reads, "full") == []
    cache.setPlaying(False)
    cache.goTo(9)
    assert cache.getPlayed() is None
    waitForJobs(cache)
    assert getFrames(reads, "full") == [9]


def testOnlyTheMasksThatChangeAreDrawnAgain(reads, tmp_path):
    box = makeBox(0, 0, 4, 4, range=(3, 5))
    cache = makeCache(tmp_path, RotoData(shapes=[box]))
    cache.goTo(4)
    waitForJobs(cache)
    assert [cache._masks[frame].max() for frame in (2, 3, 5, 6)] == [0, 255, 255, 0]
    reads.clear()
    cache.setData(RotoData(shapes=[]))
    assert cache.findUpdatedFrames() == {3, 4, 5}
    waitForJobs(cache)
    assert reads == [(4, "mask"), (3, "mask"), (5, "mask")]
    assert cache._masks[4].max() == 0 and cache.findUpdatedFrames() == set()


def testMaskDrawnBeforeAnEditIsIgnored(app, tmp_path, monkeypatch):
    canDraw = Event()

    def drawSlowly(data, *args):
        assert data.shapes or canDraw.wait(5)
        return drawMask(data, *args)

    monkeypatch.setattr(frameCache, "readImage", lambda view: np.zeros((4, 4, 3)))
    monkeypatch.setattr(frameCache, "readCopy", lambda view, divider: np.zeros((2, 2, 3)))
    monkeypatch.setattr(frameCache, "drawMask", drawSlowly)
    cache = makeCache(tmp_path)
    cache.goTo(1)
    waitFor(lambda: len([kind for _, kind in cache._jobs if kind == "mask"]) == 4)
    cache.setData(RotoData(shapes=[makeBox(0, 0, 4, 4)]))
    canDraw.set()
    waitForJobs(cache)
    assert cache.findReadyFrames() == set(FRAMES)
    assert all(mask.min() == 255 for mask in cache._masks.values())


def testEditKeepsTheImagesThatAreBeingRead(app, tmp_path, monkeypatch):
    canRead, started = Event(), []

    def readSlowly(view, divider):
        started.append(view.frame)
        assert canRead.wait(5)
        return np.zeros((2, 2, 3))

    monkeypatch.setattr(frameCache, "readImage", lambda view: np.zeros((4, 4, 3)))
    monkeypatch.setattr(frameCache, "readCopy", readSlowly)
    cache = makeCache(tmp_path)
    cache.goTo(1)
    waitFor(lambda: len(started) == 4)
    cache.setData(RotoData(shapes=[makeBox(0, 0, 4, 4)]))
    canRead.set()
    waitForJobs(cache)
    assert sorted(started) == list(FRAMES)  # Each one only once.
    assert all(mask.min() == 255 for mask in cache._masks.values())


def testMaskThatFailsIsDrawnAgainAfterAnEdit(reads, tmp_path, monkeypatch):
    draw = frameCache.drawMask
    monkeypatch.setattr(frameCache, "drawMask", lambda *args: 1 / 0)
    cache = makeCache(tmp_path)
    cache.goTo(1)
    waitForJobs(cache)
    assert cache.findUpdatedFrames() == set(FRAMES)
    monkeypatch.setattr(frameCache, "drawMask", draw)
    cache.setData(RotoData(shapes=[makeBox(0, 0, 4, 4)]))
    waitForJobs(cache)
    assert cache.findReadyFrames() == set(FRAMES)


def testSmallMaskFollowsAnImageOfAnySize():
    """858 rows become 215 at quarter size, which are a little less than 4 rows each."""
    view = View(1, 1, Path("image.png"), 2048, 858)
    data = RotoData(shapes=[makeBox(0, 0, 2048, 805)])
    mask = frameCache._drawCopyMask(data, view, np.zeros((215, 512), np.uint8))
    assert (mask[:, 0] > 0).sum() == round(805 * 215 / 858) == 202


def testCopiesOfTheOldSizeAreIgnored(app, tmp_path, monkeypatch):
    canRead, started = Event(), []

    def readSlowly(view, divider):
        started.append(view.frame)
        assert canRead.wait(5)
        return np.zeros((8 // divider, 8 // divider, 3))

    monkeypatch.setattr(frameCache, "readImage", lambda view: np.zeros((8, 8, 3)))
    monkeypatch.setattr(frameCache, "readCopy", readSlowly)
    cache = makeCache(tmp_path)
    cache.goTo(1)
    waitFor(lambda: len(started) == 4)
    cache.setDivider(4)
    cache.goTo(1)
    canRead.set()
    waitForJobs(cache)
    assert cache.findReadyFrames() == set(FRAMES)
    assert all(copy.image.shape == (2, 2, 3) for copy in cache._copies.values())


def testCopiesAreMadeAgainAtAnotherSize(app, tmp_path):
    oiio = pytest.importorskip("OpenImageIO")
    path, maskPath = tmp_path / "image.png", tmp_path / "mask.exr"
    assert oiio.ImageBuf(np.full((16, 24, 3), 90, np.uint8)).write(str(path))
    mask = np.zeros((16, 24), np.float32)
    mask[:, :8] = 1
    writeMask(maskPath, mask)
    data = RotoData(shapes=[makeBox(16, 0, 24, 16)])
    cache = FrameCache({1: View(1, 1, path, 24, 16)}, {1: maskPath}, data)
    cache.setPlaying(True)
    cache.goTo(1)
    for divider in (1, 2, 4):
        cache.setDivider(divider)
        cache.goTo(1)
        waitForJobs(cache)
        copy, mask = cache.getPlayed() or pytest.fail()
        assert copy.image.shape == (16 // divider, 24 // divider, 3) and (copy.image == 90).all()
        third = 8 // divider
        assert copy.incoming[0].tolist() == [255] * third + [0] * third * 2
        assert mask[0].tolist() == [255] * third + [0] * third + [255] * third


def testCopiesAreSavedForTheNextTime(reads, tmp_path, monkeypatch):
    oiio = pytest.importorskip("OpenImageIO")
    path = tmp_path / "image.png"
    assert oiio.ImageBuf(np.full((16, 24, 3), 90, np.uint8)).write(str(path))
    savers, toJpg = [], savedCopies._toJpg
    monkeypatch.setattr(savedCopies, "_toJpg",
                        lambda copy: savers.append(current_thread()) or toJpg(copy))
    for _ in range(2):
        cache = FrameCache({1: View(1, 1, path, 24, 16)}, {}, RotoData(),
                           SavedCopies(tmp_path / "copies"))
        cache.setPlaying(True)
        cache.goTo(1)
        played = cache.getPlayed()
        assert played and played[0].image.shape == (8, 12, 3)
        cache._threads.shutdown()  # Waits until the copy is saved.
        # The next time, the image itself is not read.
        monkeypatch.setattr(savedCopies, "readCopy", lambda view, divider: pytest.fail())
    assert len(savers) == 1 and savers[0] is not main_thread()  # The playback does not wait.


def testUnreadableImageIsReadAgainOnlyWhenItIsShown(app, tmp_path, monkeypatch):
    missing = []

    def read(view, divider=None):
        if divider:
            missing.append(view.frame)
        raise OSError(f"no image {view.frame}")

    monkeypatch.setattr(frameCache, "readImage", read)
    monkeypatch.setattr(frameCache, "readCopy", read)
    cache = makeCache(tmp_path)
    cache.goTo(1)
    assert cache.getImage() is None and cache.getProblem() == "no image 1"
    waitForJobs(cache)
    assert missing == list(FRAMES)
    monkeypatch.setattr(frameCache, "readImage", lambda view: np.zeros((4, 4, 3)))
    cache.setData(RotoData(shapes=[makeBox(0, 0, 4, 4)]))
    assert cache.getImage() is None and cache.getProblem() == "no image 1"
    cache.goTo(3)
    assert cache.getImage() is not None and cache.getProblem() == ""


def testImagesAreReadAgainOnDemand(app, tmp_path, monkeypatch):
    """A file that is being read at this moment may be the old one."""
    value, isRead = 1, Event()

    def readSlowly(view, divider=2):
        image = np.full((4, 4, 3), value)
        assert image.max() == 2 or isRead.wait(5)
        return image

    monkeypatch.setattr(frameCache, "readImage", readSlowly)
    monkeypatch.setattr(frameCache, "readCopy", readSlowly)
    cache = makeCache(tmp_path)
    cache._startJobs()
    value = 2
    cache.reload({})
    cache.goTo(1)
    isRead.set()
    waitForJobs(cache)
    assert cache.findReadyFrames() == set(FRAMES)
    images = [*cache._images.values(), *(copy.image for copy in cache._copies.values())]
    assert all(image.max() == 2 for image in images)


def testCopyIsShownWhileTheFullImageIsRead(app, tmp_path, monkeypatch):
    isRead = Event()
    copy, full = np.zeros((2, 2, 3)), np.zeros((4, 4, 3))

    def readSlowly(view):
        assert view.frame == 1 or isRead.wait(5)
        return full

    monkeypatch.setattr(frameCache, "readImage", readSlowly)
    monkeypatch.setattr(frameCache, "readCopy", lambda view, divider: copy)
    cache, ready = makeCache(tmp_path), []
    cache.imageRead.connect(ready.append)
    cache.goTo(1)
    waitFor(lambda: 2 in cache._copies)
    cache.goTo(2)
    assert cache.getImage() is copy
    isRead.set()
    waitFor(lambda: 2 in ready)
    assert cache.getImage() is full
