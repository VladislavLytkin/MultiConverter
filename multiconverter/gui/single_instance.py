"""Один экземпляр приложения: если окно уже открыто, новые файлы (например, из
контекстного меню Проводника) отправляются в него, а второе окно не появляется."""
from __future__ import annotations

import getpass
import json

from PySide6.QtCore import QObject, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket

SERVER_NAME = f"MultiConverter-{getpass.getuser()}"


def send_to_running(payload: dict, timeout_ms: int = 500) -> bool:
    sock = QLocalSocket()
    sock.connectToServer(SERVER_NAME)
    if not sock.waitForConnected(timeout_ms):
        return False
    sock.write(json.dumps(payload).encode("utf-8"))
    sock.flush()
    sock.waitForBytesWritten(timeout_ms)
    sock.disconnectFromServer()
    return True


class InstanceServer(QObject):
    received = Signal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.server = QLocalServer(self)
        self.server.newConnection.connect(self._on_conn)

    def listen(self) -> bool:
        if self.server.listen(SERVER_NAME):
            return True
        QLocalServer.removeServer(SERVER_NAME)   # остался от упавшего процесса
        return self.server.listen(SERVER_NAME)

    def _on_conn(self):
        sock = self.server.nextPendingConnection()
        buf = bytearray()

        def read():
            buf.extend(bytes(sock.readAll()))

        def done():
            read()
            try:
                self.received.emit(json.loads(buf.decode("utf-8")))
            except ValueError:
                pass
            sock.deleteLater()

        sock.readyRead.connect(read)
        sock.disconnected.connect(done)
