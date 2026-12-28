"""One UTF-8 JSON request and reply per line on inherited private pipes."""

import json
import sqlite3
import sys
from typing import BinaryIO

from .desktop import Desktop
from .history import History, default_history_path

VERSION = 1
MAX_REQUEST = 2 * 1024**2
MAX_REPLY = 16 * 1024**2


def unique(pairs: list[tuple]) -> dict:
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate fields")
    return obj


def reject_number(_value: str) -> None:
    raise ValueError("Invalid number")


def parse(raw: bytes, previous: int) -> dict:
    data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique, parse_constant=reject_number)
    if (not isinstance(data, dict) or data.keys() != {"v", "id", "op", "args"}
            or type(data["id"]) is not int or not previous < data["id"] <= 2**53 - 1
            or not isinstance(data["op"], str) or not isinstance(data["args"], dict)):
        raise ValueError("Invalid desktop message")
    return data


def reply(out: BinaryIO, key: int, *, result: dict | None = None, error: str | None = None) -> None:
    payload = {"v": VERSION, "id": key, "result": result, "error": error}
    try:
        encoded = json.dumps(payload, allow_nan=False, ensure_ascii=False, separators=(",", ":")).encode()
    except (ValueError, TypeError, RecursionError):
        encoded = b""
    if not encoded or len(encoded) + 1 > MAX_REPLY:
        payload.update(result=None, error="This result is invalid or too large. Try a smaller selection.")
        encoded = json.dumps(payload).encode()
    out.write(encoded + b"\n")
    out.flush()


def serve(source: BinaryIO, out: BinaryIO, history_path=None) -> None:
    previous = 0
    desktop = None
    try:
        while raw := source.readline(MAX_REQUEST + 1):
            if len(raw) > MAX_REQUEST or not raw.endswith(b"\n"):
                reply(out, 0, error="The message exceeds the desktop limit or is incomplete.")
                break
            try:
                data = parse(raw, previous)
            except (ValueError, RecursionError):
                reply(out, 0, error="Invalid desktop request. Reopen Meridian.")
                break
            previous = data["id"]
            if type(data["v"]) is not int or data["v"] != VERSION:
                reply(out, previous, error="The app and worker versions differ. Reinstall the matching package.")
                break
            try:
                if desktop is None:
                    desktop = Desktop(History(history_path or default_history_path()))
                result = desktop.execute(data["op"], data["args"])
            except (sqlite3.Error, OSError):
                reply(out, previous, error="Local storage is unavailable. Check free space and access, then retry.")
            except (UnicodeError, RecursionError, OverflowError):
                reply(out, previous, error="Check the text encoding, size and numeric limits of this request.")
            except (ValueError, RuntimeError) as exc:
                # Validation and provider errors originate from the fixed, local message set.
                reply(out, previous, error=str(exc)[:512])
            except Exception:
                reply(out, previous, error="Meridian could not complete this request. Check local history and retry.")
            else:
                reply(out, previous, result=result)
    except (BrokenPipeError, ConnectionResetError):
        pass
    finally:
        if desktop:
            desktop.close()


def main() -> None:
    # Keep any incidental dependency output away from the framed protocol.
    out = sys.stdout.buffer
    sys.stdout = sys.stderr
    serve(sys.stdin.buffer, out)


if __name__ == "__main__":
    main()
