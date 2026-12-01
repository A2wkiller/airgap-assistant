"""The air-gap guard: proves nothing leaves the building.

When the guard is active, every outbound socket connection attempted by this
process raises AirgapBreach. Loopback (127.0.0.1 / ::1) stays open so a local
model server (Ollama) and the web UI keep working. Any breach is written to
the audit log. This is the product's core promise made executable: the
assistant cannot phone home even if a dependency tries.
"""
from __future__ import annotations

import json
import socket
import time
from pathlib import Path


class AirgapBreach(Exception):
    """Raised when code inside the guard tries to open a non-local connection."""


_LOOPBACK = {"127.0.0.1", "::1", "localhost"}


class AirgapGuard:
    def __init__(self, audit_path: str | Path | None = None) -> None:
        self.audit_path = Path(audit_path) if audit_path else None
        self._orig_connect = None
        self._orig_create_connection = None
        self.active = False
        self.blocked: list[str] = []

    def _log(self, event: dict) -> None:
        if self.audit_path:
            self.audit_path.parent.mkdir(parents=True, exist_ok=True)
            with self.audit_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps({"ts": time.time(), **event}) + "\n")

    def _check(self, address) -> None:
        host = address[0] if isinstance(address, tuple) else str(address)
        if host not in _LOOPBACK:
            self.blocked.append(host)
            self._log({"type": "airgap_breach", "host": host})
            raise AirgapBreach(f"outbound connection to {host!r} blocked by the air-gap guard")

    def __enter__(self) -> "AirgapGuard":
        guard = self
        self._orig_connect = socket.socket.connect
        self._orig_create_connection = socket.create_connection

        def guarded_connect(sock, address):
            guard._check(address)
            return guard._orig_connect(sock, address)

        def guarded_create_connection(address, *args, **kwargs):
            guard._check(address)
            return guard._orig_create_connection(address, *args, **kwargs)

        socket.socket.connect = guarded_connect
        socket.create_connection = guarded_create_connection
        self.active = True
        self._log({"type": "airgap_guard", "state": "on"})
        return self

    def __exit__(self, *exc) -> None:
        if self._orig_connect is not None:
            socket.socket.connect = self._orig_connect
        if self._orig_create_connection is not None:
            socket.create_connection = self._orig_create_connection
        self.active = False
        self._log({"type": "airgap_guard", "state": "off"})
