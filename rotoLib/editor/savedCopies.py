"""Small copies of the images saved on the disk, to open a sequence faster the next time."""
import os
from concurrent.futures import ThreadPoolExecutor
from contextlib import suppress
from hashlib import sha256
from pathlib import Path
from threading import Lock

import numpy as np
from PySide6.QtCore import QBuffer, QStandardPaths
from PySide6.QtGui import QImage, QImageReader

from rotoLib.editor.display import readCopy
from rotoLib.sequence import View

MAX_SIZE = 4 * 1024 ** 3  # Of the folder, in bytes.
QUALITY = 95  # From there, Qt keeps all the details of the colors.
VERSION = 1  # To change when the copies are made in another way, to not use the old ones.
END_OF_JPG = b"\xff\xd9"


def findCopiesFolder() -> Path:
    """Return the folder of the copies, in the cache of the user."""
    folder = QStandardPaths.writableLocation(QStandardPaths.GenericCacheLocation)
    return Path(folder, "mrRoto", "copies")


class SavedCopies:
    """The copies in a folder, which stay under a size limit. Several threads can use them.

    shortcut: the copies that another open editor adds are only counted when the folder is listed,
    so two editors can go over the limit together. List it more often if this is a problem.
    """

    def __init__(self, folder: Path, maxSize: int = MAX_SIZE) -> None:
        self.maxSize: int = maxSize
        self.size: int = 0  # Of all the copies, in bytes.
        self._folder: Path = folder
        self._lock: Lock = Lock()  # Only one thread at a time changes the folder and the size.
        # Without this, Qt refuses to read the copies that need more than 256 MB of memory.
        QImageReader.setAllocationLimit(0)
        self._deleteOldest(maxSize)

    def readOrSave(self, view: View, divider: int,
                   threads: ThreadPoolExecutor | None = None) -> np.ndarray:
        """Return the small copy of a view from the folder, or make and save it. See readCopy.

        With threads, one of them saves the copy, so that it is returned sooner.
        """
        path = _findPath(self._folder, view, divider)
        try:
            return _readSaved(path)
        except OSError:  # It is not there yet, or it is damaged.
            copy = readCopy(view, divider)
        if threads:
            threads.submit(self._save, path, copy)
        else:
            self._save(path, copy)
        return copy

    def _save(self, path: Path, copy: np.ndarray) -> None:
        """Save a copy, if possible."""
        content = _toJpg(copy)
        with suppress(OSError), self._lock:  # The disk may be full. Only the next time needs it.
            self._write(path, content)

    def _write(self, path: Path, content: bytes) -> None:
        """Write a copy. It gets its name at the end, so that nobody reads half of it."""
        if self.size + len(content) > self.maxSize:
            # A little more than needed, as listing the folder for each copy would be slow.
            self._deleteOldest(self.maxSize * 9 // 10)
        self._folder.mkdir(parents=True, exist_ok=True)
        # Another thread may have just saved the same copy.
        replacedSize = path.stat().st_size if path.exists() else 0
        temporary = path.with_suffix(f".{os.getpid()}.jpg")
        try:
            temporary.write_bytes(content)
            os.replace(temporary, path)
        except OSError:
            temporary.unlink(missing_ok=True)
            raise
        self.size += len(content) - replacedSize

    def _deleteOldest(self, maxSize: int) -> None:
        """Delete the copies that were not used for the longest time, and count the others."""
        total = 0
        for _, size, path in sorted(_listFiles(self._folder), reverse=True):
            total += size
            if total > maxSize:
                with suppress(OSError):  # Another editor may be reading it.
                    path.unlink()
                    total -= size
        self.size = total


def _listFiles(folder: Path) -> list[tuple[float, int, Path]]:
    """Return the date of the last use, the size and the path of each copy."""
    files: list[tuple[float, int, Path]] = []
    with suppress(OSError), os.scandir(folder) as entries:  # It may not be there yet.
        for entry in entries:
            with suppress(OSError):  # Another editor may have just renamed or deleted it.
                files.append((entry.stat().st_mtime, entry.stat().st_size, Path(entry.path)))
    return files


def _findPath(folder: Path, view: View, divider: int) -> Path:
    """Return the path of a copy. An image that changes gets another one."""
    stat = view.path.stat()
    content = (VERSION, view.path, view.width, view.height, stat.st_size, stat.st_mtime_ns,
               divider)
    name = sha256("\n".join(map(str, content)).encode()).hexdigest()[:32]
    return folder / f"{name}.jpg"


def _readSaved(path: Path) -> np.ndarray:
    """Return the pixels of a saved copy, and remember that it was used now."""
    os.utime(path)
    content = path.read_bytes()
    # Not from the content: QImage.fromData would stop the window while it decodes.
    image = QImage(str(path)).convertToFormat(QImage.Format_RGB888)
    # Without the mark at its end, a part of the file is missing, but Qt would still read the rest.
    if image.isNull() or not content.endswith(END_OF_JPG):
        raise OSError(f"'{path}' is damaged.")
    height, width, rowSize = image.height(), image.width(), image.bytesPerLine()
    rows = np.frombuffer(image.constBits(), np.uint8).reshape(height, rowSize)
    return rows[:, :width * 3].reshape(height, width, 3).copy()


def _toJpg(copy: np.ndarray) -> bytes:
    """Return the content of the JPG file of a copy.

    OpenImageIO must not write it: when the disk is full, its JPG library closes the editor.
    """
    height, width = copy.shape[:2]
    image = QImage(copy.data, width, height, copy.strides[0], QImage.Format_RGB888)
    buffer = QBuffer()
    # PySide says that the format is in bytes, but only accepts a string.
    image.save(buffer, "JPG", QUALITY)  # pyright: ignore[reportCallIssue, reportArgumentType]
    return bytes(buffer.data().data())
