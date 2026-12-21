"""greetd IPC: a 4-byte native-endian length, then a JSON message, over $GREETD_SOCK."""
import json
import os
import socket
import struct


def send(sock: socket.socket, msg: dict) -> None:
    data = json.dumps(msg).encode()
    sock.sendall(struct.pack("=I", len(data)) + data)


def _read(sock: socket.socket, n: int) -> bytes:
    buf = b""
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise ConnectionError("greetd closed the socket")
        buf += chunk
    return buf


def recv(sock: socket.socket) -> dict:
    (size,) = struct.unpack("=I", _read(sock, 4))
    return json.loads(_read(sock, size))


class Greetd:
    """One login attempt at a time: login() answers (ok, message)."""

    def __init__(self, path: str | None = None) -> None:
        self.path = path or os.environ["GREETD_SOCK"]
        self.connect()

    def connect(self) -> None:
        self.sock = socket.socket(socket.AF_UNIX)
        self.sock.connect(self.path)

    def ask(self, msg: dict) -> dict:
        send(self.sock, msg)
        return recv(self.sock)

    def login(self, user: str, password: str, cmd: list[str], env: list[str] | None = None) -> tuple[bool, str]:
        try:
            return self.attempt(user, password, cmd, env)
        except (OSError, ValueError):  # a dead or confused socket would fail every later try
            self.sock.close()
            self.connect()
            raise

    def attempt(self, user: str, password: str, cmd: list[str], env: list[str] | None) -> tuple[bool, str]:
        reply = self.ask({"type": "create_session", "username": user})
        while True:
            kind = reply.get("type")
            if kind == "auth_message":
                if reply.get("auth_message_type") == "secret":
                    reply = self.ask({"type": "post_auth_message_response", "response": password})
                elif reply.get("auth_message_type") == "visible":
                    self.ask({"type": "cancel_session"})
                    return False, "This login asks for more than a password"
                else:  # info and error messages need an empty answer
                    reply = self.ask({"type": "post_auth_message_response", "response": None})
            elif kind == "success":
                break
            else:
                self.ask({"type": "cancel_session"})
                return False, reply.get("description") or "Login failed"
        reply = self.ask({"type": "start_session", "cmd": cmd, "env": env or []})
        if reply.get("type") == "success":
            return True, ""
        self.ask({"type": "cancel_session"})
        return False, reply.get("description") or "Could not start the session"
