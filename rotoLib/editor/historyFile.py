"""File that keeps the states of a history, so that they survive a crash.

There is one line per state, with tabs between its parts: the number of states before it, its name,
and its text. For example, after three states and two undos, the line of a new state starts with 1:
it comes after the first state, and replaces the two others. So a change only adds a line, and never
writes the file again.
"""
import json
import os
from hashlib import sha256
from pathlib import Path

from PySide6.QtCore import QLockFile, QStandardPaths


def findHistoryPath(nodeName: str, scene: str, sfmData: str) -> Path:
    """Return the path of the history of a node, in the local data of the user.

    Each input has its own history, because the shapes of a sequence do not fit another one.
    Each scene too, because two versions of a scene can have the same node and the same input.
    """
    folder = QStandardPaths.writableLocation(QStandardPaths.GenericDataLocation)
    pathsHash = sha256(f"{scene}\n{sfmData}".encode()).hexdigest()[:16]
    return Path(folder, "mrRoto", "history", f"{nodeName}_{pathsHash}.txt")


class HistoryFile:
    """The lines of the file. The texts must be JSON, which has no tabs and no line breaks.

    Only one editor can use the file at a time, as each line depends on the previous ones.
    """

    def __init__(self, path: Path) -> None:
        self._path: Path = path
        self._lock: QLockFile = QLockFile(f"{path}.lock")  # Released with this object.
        self._lock.setStaleLockTime(0)  # Never too old. The lock of a crashed editor is ignored.

    def read(self) -> list[tuple[int, str, str]]:
        """Lock the file. Return the number of states before each state, its name and its text."""
        self._path.parent.mkdir(parents=True, exist_ok=True)
        if not self._lock.tryLock(0):
            raise OSError("Another editor uses it, or the folder cannot be written. If no other "
                          f"editor is open, delete {self._path}.lock.")
        if not self._path.exists():
            return []
        content = self._path.read_bytes()
        size = content.rfind(b"\n") + 1
        if size < len(content):
            os.truncate(self._path, size)  # A crash cut the last line.
        states: list[tuple[int, str, str]] = []
        for line in content[:size].decode("ascii").splitlines():
            kept, name, text = line.split("\t")
            states.append((int(kept), json.loads(name), text))
        return states

    def add(self, kept: int, name: str, text: str) -> None:
        """Write a state that comes after the first ones, and replaces the next ones."""
        with self._path.open("ab") as file:
            file.write(f"{kept}\t{json.dumps(name)}\t{text}\n".encode("ascii"))
            file.flush()
            os.fsync(file.fileno())  # Survives a crash of the computer too. It takes about 1 ms.
