"""Images of the sequence kept in memory, and read in the background."""
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from PySide6.QtCore import QObject, Signal

from rotoLib.editor.display import readCopy, readImage
from rotoLib.sequence import View

THREAD_COUNT = 4
# In bytes. In 4K, it is about 600 small copies, and 10 full images.
COPY_MEMORY = 4 * 1024 ** 3
IMAGE_MEMORY = 1024 ** 3


class FrameCache(QObject):
    """Keeps a small copy of each image, and the last images at full size.

    The threads only read the files. They give their results to the main thread with a signal, and
    only the main thread uses the cache, so it needs no lock.
    Each time a thread is free, it gets the most useful job of this moment. So the images are
    always read from the current frame outwards, even if it has just changed.
    """

    imageRead = Signal(int)  # The full image of this frame is ready, or cannot be read.
    _jobDone = Signal(int, int, bool, object)

    def __init__(self, views: dict[int, View]) -> None:
        super().__init__()
        self._views: dict[int, View] = views  # By frame.
        self._frame: int = next(iter(views))  # The current frame.
        self._copies: dict[int, np.ndarray] = {}
        self._images: dict[int, np.ndarray] = {}  # The last one used is at the end.
        self._problems: dict[int, str] = {}  # Why some images cannot be read.
        # The jobs of the threads: a frame, and True for its full image or False for its copy.
        self._jobs: set[tuple[int, bool]] = set()
        self._version: int = 0  # Changes when the results of the present jobs become useless.
        self._threads: ThreadPoolExecutor = ThreadPoolExecutor(THREAD_COUNT)
        pixelCount = views[self._frame].width * views[self._frame].height
        # The copies have 3 bytes per pixel, and the full images 3 numbers of 4 bytes.
        self._maxCopies: int = max(1, COPY_MEMORY // (pixelCount // 4 * 3 + 1))
        self._maxImages: int = max(1, IMAGE_MEMORY // (pixelCount * 12))
        self._jobDone.connect(self._onJobDone)

    def goTo(self, frame: int) -> None:
        """Change the current frame, and make sure that it has an image that can be shown.

        Without its copy, the full image is read at once. Otherwise, a thread reads it.
        """
        self._frame = frame
        self._problems.pop(frame, None)  # The file may be there now.
        if frame in self._images:
            self._images[frame] = self._images.pop(frame)
        elif frame not in self._copies:
            self._keepResult(frame, True, self._read(frame, True))
        self._startJobs()

    def getImage(self, frame: int) -> np.ndarray | None:
        """Return the full image of a frame, or its copy, or None. See readImage and readCopy."""
        return self._images.get(frame, self._copies.get(frame))

    def getProblem(self, frame: int) -> str:
        """Return why the image of a frame cannot be read, or an empty text."""
        return self._problems.get(frame, "")

    def clear(self) -> None:
        """Forget all the images, which may have changed on the disk."""
        self._version += 1
        for known in (self._images, self._copies, self._problems):
            known.clear()

    def _startJobs(self) -> None:
        """Give a job to each free thread."""
        while len(self._jobs) < THREAD_COUNT and (job := self._findNextJob()):
            self._jobs.add(job)
            self._threads.submit(self._runJob, self._version, *job)

    def _findNextJob(self) -> tuple[int, bool] | None:
        """Return the full image of the current frame, or else the closest copy that is missing."""
        jobs = [(self._frame, True)] if self._frame not in self._images else []
        jobs += [(frame, False) for frame in self._findUsefulFrames() if frame not in self._copies]
        return next((job for job in jobs
                     if job not in self._jobs and job[0] not in self._problems), None)

    def _findUsefulFrames(self) -> list[int]:
        """Return the frames whose copies fit in the memory, from the current one outwards."""
        frames = sorted(self._views, key=lambda frame: abs(frame - self._frame))
        return frames[:self._maxCopies]

    def _runJob(self, version: int, frame: int, isFull: bool) -> None:
        """Read an image in a thread."""
        self._jobDone.emit(version, frame, isFull, self._read(frame, isFull))

    def _read(self, frame: int, isFull: bool) -> np.ndarray | str:
        """Return the full image of a frame or its copy, or why it cannot be read."""
        try:
            return (readImage if isFull else readCopy)(self._views[frame])
        except Exception as error:  # Any other one would be lost in a thread, with its job.
            return str(error)

    def _onJobDone(self, version: int, frame: int, isFull: bool,
                   result: np.ndarray | str) -> None:
        self._jobs.remove((frame, isFull))
        if version == self._version:
            self._keepResult(frame, isFull, result)
        self._startJobs()
        if isFull:
            self.imageRead.emit(frame)

    def _keepResult(self, frame: int, isFull: bool, result: np.ndarray | str) -> None:
        """Keep what was read, and drop what no longer fits in the memory."""
        if isinstance(result, str):
            self._problems[frame] = result
        elif isFull:
            self._images[frame] = result
            if len(self._images) > self._maxImages:
                del self._images[next(iter(self._images))]
        else:
            self._copies[frame] = result
            if len(self._copies) > self._maxCopies:
                useful = set(self._findUsefulFrames())
                del self._copies[next(other for other in self._copies if other not in useful)]
