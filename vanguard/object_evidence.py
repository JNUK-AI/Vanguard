"""Validate local compilation evidence across source revisions."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import tempfile


def _digest(value: bytes) -> str:
    """Hash one input. @satisfies REQ-VG-011-18"""
    return hashlib.sha256(value).hexdigest()


def _encode(value: object) -> bytes:
    """Encode evidence deterministically. @satisfies REQ-VG-011-18"""
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def _publish(path: Path, data: bytes) -> None:
    """Publish a complete file in one operation. @satisfies REQ-VG-011-18"""
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        staged = Path(tmp) / "entry"
        staged.write_bytes(data)
        os.replace(staged, path)


class ObjectEvidence:
    """Bind an object to its build context and compiler dependency list.

    @satisfies REQ-VG-011-18
    """

    def __init__(self, root: Path, context: list[str], inputs: list[Path]):
        """Include file names to detect new shadowing headers. @satisfies REQ-VG-011-18"""
        self.inputs = {str(p): _digest(p.read_bytes()) for p in inputs}
        identity = [_digest(Path(__file__).read_bytes()), context, sorted(self.inputs)]
        self.root = root / _digest(_encode(identity))

    def restore(self, src: Path, obj: Path) -> bool:
        """Validate the receipt and object before copying bytes. @satisfies REQ-VG-011-18"""
        key = _digest(str(src).encode())
        try:
            envelope = json.loads((self.root / (key + ".json")).read_bytes())
            receipt = envelope["receipt"]
            if envelope["digest"] != _digest(_encode(receipt)):
                return False
            deps = receipt["dependencies"]
            if receipt["context"] != self.root.name or receipt["source"] != str(src):
                return False
            if not isinstance(deps, dict) or str(src) not in deps:
                return False
            if any(self.inputs[name] != digest for name, digest in deps.items()):
                return False
            data = (self.root / (key + ".o")).read_bytes()
            if not data or _digest(data) != receipt["object"]:
                return False
        except (OSError, ValueError, KeyError, TypeError, RecursionError):
            return False
        obj.write_bytes(data)
        return True

    def store(self, src: Path, obj: Path, dep: Path) -> None:
        """Accept only complete Centurion dependency records. @satisfies REQ-VG-011-18"""
        key = _digest(str(src).encode())
        try:
            rule = dep.read_text().replace("\\\n", " ")
            target, sep, names = rule.partition(": ")
            files = names.split()
            if not sep or target != str(obj) or not files or files[0] != str(src):
                return
            dependencies = {name: self.inputs[name] for name in files}
            data = obj.read_bytes()
            receipt = {"context": self.root.name, "source": str(src),
                       "dependencies": dependencies, "object": _digest(data)}
            envelope = {"digest": _digest(_encode(receipt)), "receipt": receipt}
            _publish(self.root / (key + ".o"), data)
            _publish(self.root / (key + ".json"), _encode(envelope))
        except (OSError, ValueError, KeyError):
            return
