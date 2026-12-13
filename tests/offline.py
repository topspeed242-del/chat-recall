"""No test may reach a real Ollama.

Every test module imports this first: any connection to Ollama's port then fails at once, as if Ollama were not
running, so a test that forgot its stand-in for the search model fails instead of using a real one.
"""
import socket

PORT = 11434
_real_create = socket.create_connection
_real_connect = socket.socket.connect


class EngineBlocked(ConnectionRefusedError):
    pass


def _port(address) -> int | None:
    try:
        return int(address[1])
    except (TypeError, ValueError, IndexError):
        return None


def _create(address, *args, **kwargs):
    if _port(address) == PORT:
        raise EngineBlocked(f"tests may not reach Ollama ({address[0]}:{PORT})")
    return _real_create(address, *args, **kwargs)


def _connect(self, address):
    if _port(address) == PORT:
        raise EngineBlocked(f"tests may not reach Ollama ({address[0]}:{PORT})")
    return _real_connect(self, address)


socket.create_connection = _create
socket.socket.connect = _connect
