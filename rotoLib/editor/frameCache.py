"""Images and masks of the sequence kept in memory, and made in the background."""
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path
from typing import Any, NamedTuple

import numpy as np
from PySide6.QtCore import QObject, Signal

from rotoLib.editor.display import readCopy, readImage, readMaskCopy, toBytes
from rotoLib.editor.savedCopies import SavedCopies
from rotoLib.rasterizer import Output, drawMask
from rotoLib.sequence import View
from rotoLib.shapes import RotoData, findChangedFrames

THREAD_COUNT = 4
# In bytes. In 4K, it is about 350 small copies at half size, and 10 full images.
COPY_MEMORY = 4 * 1024 ** 3
IMAGE_MEMORY = 1024 ** 3

# What a job makes for a frame.
IMAGE = "image"  # The image at full size.
COPY = "copy"    # The small copies of the image and of its incoming mask.
MASK = "mask"    # The small mask, which is the incoming one corrected by the shapes.
Job = tuple[int, str]


class Copy(NamedTuple):
    """Small copies for the playback, with values from 0 to 255. See readCopy."""
    image: np.ndarray
    incoming: np.ndarray  # The incoming mask, black if there is none.


class FrameCache(QObject):
    """Keeps a small copy of each image with its mask, and the last images at full size.

    The threads only read files and draw masks. They give their results to the main thread with a
    signal, and only the main thread uses the cache, so it needs no lock.
    Each time a thread is free, it gets the most useful job of this moment. So the images are
    always read from the current frame outwards, even if it has just changed.
    """

    imageRead = Signal(int)  # The full image of this frame is ready, or cannot be read.
    copiesChanged = Signal()
    _jobDone = Signal(int, int, str, object)

    def __init__(self, views: dict[int, View], maskPaths: dict[int, Path], data: RotoData,
                 savedCopies: SavedCopies | None = None, output: Output = Output()) -> None:
        """Start without any image. With savedCopies, the copies are also on the disk."""
        super().__init__()
        self._views: dict[int, View] = views  # By frame, like all the others.
        self._maskPaths: dict[int, Path] = maskPaths
        self._data: RotoData = data
        self._output: Output = output
        self._savedCopies: SavedCopies | None = savedCopies
        self._frame: int = next(iter(views))  # The current frame.
        self._isPlaying: bool = False
        self._divider: int = 2  # The copies are at half size.
        self._images: dict[int, np.ndarray] = {}  # The last one used is at the end.
        self._copies: dict[int, Copy] = {}
        self._masks: dict[int, np.ndarray] = {}  # Only for frames that have a copy.
        self._problems: dict[Job, str] = {}  # Why some jobs have failed.
        self._jobs: set[Job] = set()  # Those of the threads.
        # Changes when the results of the present jobs of a kind become useless.
        self._versions: dict[str, int] = {IMAGE: 0, COPY: 0, MASK: 0}
        self._threads: ThreadPoolExecutor = ThreadPoolExecutor(THREAD_COUNT)
        self._jobDone.connect(self._onJobDone)

    def goTo(self, frame: int) -> None:
        """Change the current frame, and make sure that it has something to show.

        What is missing is made at once: the copy and its mask during the playback, or the full
        image if there is no copy. Otherwise, a thread reads the full image.
        """
        self._frame = frame
        for kind in (IMAGE, COPY):
            self._problems.pop((frame, kind), None)  # The file may be there now.
        if self._isPlaying:
            if frame not in self._copies:
                self._doNow(COPY)
            if frame in self._copies and frame not in self._masks:
                self._doNow(MASK)
        elif frame in self._images:
            self._images[frame] = self._images.pop(frame)
        elif frame not in self._copies:
            self._doNow(IMAGE)
        self._startJobs()

    def setPlaying(self, isPlaying: bool) -> None:
        """Start or stop the playback, which only shows the copies."""
        self._isPlaying = isPlaying

    def setDivider(self, divider: int) -> None:
        """Make the copies again at another size: 1 for the full size, 2 for the half..."""
        self._divider = divider
        self._forgetJobs(COPY, MASK)
        self._copies.clear()
        self._masks.clear()
        self.copiesChanged.emit()

    def setData(self, data: RotoData) -> None:
        """Draw the masks again with other shapes, only where they change."""
        changed = findChangedFrames(self._data, data)
        self._data = data
        if changed:
            self._redrawMasks(*changed)

    def setOutput(self, output: Output) -> None:
        """Draw all the masks again with other settings of the node."""
        self._output = output
        self._redrawMasks(min(self._views), max(self._views))

    def _redrawMasks(self, first: float, last: float) -> None:
        """Draw the masks of a range of frames again."""
        self._forgetJobs(MASK)
        self._masks = {frame: mask for frame, mask in self._masks.items()
                       if not first <= frame <= last}
        self.copiesChanged.emit()
        if self._isPlaying:
            self.goTo(self._frame)  # The playback needs the new mask at once.
        else:
            self._startJobs()

    def reload(self, maskPaths: dict[int, Path]) -> None:
        """Forget what was read, as the files have changed, and use other incoming masks."""
        self._maskPaths = maskPaths
        self._forgetJobs(IMAGE, COPY, MASK)
        for known in (self._images, self._copies, self._masks):
            known.clear()
        self.copiesChanged.emit()

    def getImage(self) -> np.ndarray | None:
        """Return the full image of the current frame, or its copy, or None.

        See readImage and readCopy.
        """
        if self._frame in self._images:
            return self._images[self._frame]
        copy = self._copies.get(self._frame)
        return copy.image if copy else None

    def getPlayed(self) -> tuple[Copy, np.ndarray] | None:
        """Return the copy to show during the playback and its mask, if the image can be read."""
        if not self._isPlaying or self._frame not in self._masks:
            return None
        return self._copies[self._frame], self._masks[self._frame]

    def getProblem(self) -> str:
        """Return why the image of the current frame cannot be read, or an empty text."""
        return (self._problems.get((self._frame, IMAGE))
                or self._problems.get((self._frame, COPY), ""))

    def findReadyFrames(self) -> set[int]:
        """Return the frames that are ready for the playback."""
        return set(self._masks)

    def findUpdatedFrames(self) -> set[int]:
        """Return the frames whose mask will be drawn again."""
        return self._copies.keys() - self._masks.keys()

    def _forgetJobs(self, *kinds: str) -> None:
        """Ignore the problems of these kinds of jobs, and the results of those that still run."""
        for kind in kinds:
            self._versions[kind] += 1
        self._problems = {job: problem for job, problem in self._problems.items()
                          if job[1] not in kinds}

    def _startJobs(self) -> None:
        """Give a job to each free thread."""
        while len(self._jobs) < THREAD_COUNT:
            job = next((job for job in self._listMissing()
                        if job not in self._jobs and job not in self._problems), None)
            if not job:
                return
            self._jobs.add(job)
            self._threads.submit(self._runJob, self._versions[job[1]], job, self._prepare(*job))

    def _listMissing(self) -> Iterator[Job]:
        """Give what is not in the memory, with the most useful first."""
        if not self._isPlaying and self._frame not in self._images:
            yield self._frame, IMAGE
        for frame in self._findUsefulFrames():
            if frame not in self._copies:
                yield frame, COPY
            elif frame not in self._masks:
                yield frame, MASK

    def _findUsefulFrames(self) -> list[int]:
        """Return the frames whose copies fit in the memory, with the most useful first.

        They go from the current frame outwards, or follow it during the playback, which loops.
        """
        frames = list(self._views)
        if self._isPlaying:
            index = frames.index(self._frame)
            frames = frames[index:] + frames[:index]
        else:
            frames.sort(key=lambda frame: abs(frame - self._frame))
        view = self._views[self._frame]
        # For each pixel, 3 bytes of image, and one for each of the two masks.
        size = view.width * view.height * 5 // self._divider ** 2
        return frames[:max(1, COPY_MEMORY // max(1, size))]

    def _prepare(self, frame: int, kind: str,
                 threads: ThreadPoolExecutor | None = None) -> Callable[[], Any]:
        """Return the function that does a job. A thread can run it: it does not use the cache.

        See readOrSave for the threads.
        """
        view = self._views[frame]
        if kind == IMAGE:
            return partial(readImage, view)
        if kind == COPY:
            return partial(_readCopies, view, self._maskPaths.get(frame), self._divider,
                           self._savedCopies, threads)
        return partial(_drawCopyMask, self._data, view, self._copies[frame].incoming,
                       self._output)

    def _doNow(self, kind: str) -> None:
        """Do a job of the current frame in the main thread."""
        # Saving a copy here would take longer than a frame of the playback, so a thread does it.
        function = self._prepare(self._frame, kind, self._threads)
        self._keepResult((self._frame, kind), _run(function))

    def _runJob(self, version: int, job: Job, function: Callable[[], Any]) -> None:
        """Do a job in a thread."""
        self._jobDone.emit(version, *job, _run(function))

    def _onJobDone(self, version: int, frame: int, kind: str, result: Any) -> None:
        self._jobs.remove((frame, kind))
        if version == self._versions[kind]:
            self._keepResult((frame, kind), result)
        self._startJobs()
        if kind == IMAGE:
            self.imageRead.emit(frame)

    def _keepResult(self, job: Job, result: Any) -> None:
        """Keep the result of a job, and drop what no longer fits in the memory."""
        frame, kind = job
        if isinstance(result, str):
            self._problems[job] = result
        elif kind == IMAGE:
            self._images[frame] = result
            if len(self._images) > max(1, IMAGE_MEMORY // result.nbytes):
                del self._images[next(iter(self._images))]
        elif kind == COPY:
            self._copies[frame] = result
            useful = set(self._findUsefulFrames())
            if len(self._copies) > len(useful):
                dropped = next(other for other in self._copies if other not in useful)
                del self._copies[dropped]
                self._masks.pop(dropped, None)
        elif frame in self._copies:  # It may have been dropped meanwhile.
            self._masks[frame] = result
        if kind != IMAGE:
            self.copiesChanged.emit()


def _run(function: Callable[[], Any]) -> Any:
    """Return the result of a job, or the text of its error."""
    try:
        return function()
    except Exception as error:  # Any other one would be lost in a thread, with its job.
        return str(error)


def _readCopies(view: View, maskPath: Path | None, divider: int,
                savedCopies: SavedCopies | None, threads: ThreadPoolExecutor | None) -> Copy:
    """Return the small copies of an image and of its incoming mask. See readOrSave."""
    if savedCopies:
        image = savedCopies.readOrSave(view, divider, threads)
    else:
        image = readCopy(view, divider)
    incoming = np.zeros(image.shape[:2], np.uint8)
    try:
        if maskPath:
            incoming = readMaskCopy(maskPath, view, divider)
    except (OSError, ValueError):
        pass  # The mask starts black, and the editor says why when the playback stops.
    return Copy(image, incoming)


def _drawCopyMask(data: RotoData, view: View, incoming: np.ndarray,
                  output: Output) -> np.ndarray:
    """Return the small mask of an image, from the small copy of its incoming mask."""
    height, width = incoming.shape
    mask = drawMask(data, view.frame, incoming / np.float32(255),
                    (width / view.width, height / view.height), output)
    return toBytes(mask)
