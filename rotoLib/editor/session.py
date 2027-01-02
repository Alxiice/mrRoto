"""Link between the editor and its node in Meshroom.

A session file holds the shapes and the paths. Standard input and output carry short messages:

- editor to Meshroom: `saved`, when the shapes are in the file.
- Meshroom to editor: `ok` or `refused: reason` after a save, `show` to bring the window forward,
  `blocked: reason` when the node no longer matches the editor, `unblocked` when it does again,
  `output: {...}` when the output settings of the node change, as in the session file.
"""
import json
import os
import sys
from pathlib import Path
from threading import Thread
from typing import Any

from PySide6.QtCore import QObject, Signal

from rotoLib.rasterizer import Output
from rotoLib.shapes import RotoData, fromJson, toJson

REFUSED = "refused: "
BLOCKED = "blocked: "
OUTPUT = "output: "


class Session(QObject):
    """Content of the session file, and messages from Meshroom."""

    saved = Signal()
    refused = Signal(str)  # With the reason.
    shown = Signal()
    blocked = Signal(str)  # With the reason, or an empty text when the editor is free again.
    outputChanged = Signal(Output)

    def __init__(self, path: str | Path) -> None:
        super().__init__()
        self.path: Path = Path(path)
        content: dict[str, Any] = json.loads(self.path.read_text("utf-8"))
        self._content: dict[str, Any] = content
        self.nodeName: str = content["nodeName"]
        self.nodeLabel: str = content["nodeLabel"]
        self.scene: str = content["scene"]
        self.sfmData: str = content["sfmData"]
        self.masksFolder: str = content["masksFolder"]
        self.output: Output = Output(**content["output"])  # When the editor opens.
        self.data: RotoData = fromJson(content["shapes"])

    def listen(self) -> None:
        """Receive the messages in a thread, as reading them blocks."""
        Thread(target=self._readMessages, daemon=True).start()

    def save(self) -> None:
        """Send the shapes to Meshroom. The answer comes later, as a signal."""
        # The file is not read again: a failed save can leave it empty.
        self._content["shapes"] = toJson(self.data)
        self.path.write_text(json.dumps(self._content), "utf-8")
        print("saved", flush=True)

    def receive(self, message: str) -> None:
        """Emit the signal of a message."""
        if message == "ok":
            self.saved.emit()
        elif message == "show":
            self.shown.emit()
        elif message.startswith(REFUSED):
            self.refused.emit(message.removeprefix(REFUSED))
        elif message.startswith(BLOCKED):
            self.blocked.emit(message.removeprefix(BLOCKED))
        elif message == "unblocked":
            self.blocked.emit("")
        elif message.startswith(OUTPUT):
            self.outputChanged.emit(Output(**json.loads(message.removeprefix(OUTPUT))))

    def _readMessages(self) -> None:
        # Reading sys.stdin would keep it locked, and Python could not exit.
        while received := os.read(sys.stdin.fileno(), 4096):
            for message in received.decode("utf-8").splitlines():
                self.receive(message)
        self.refused.emit("Meshroom is closed")
