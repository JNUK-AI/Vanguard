"""TOML configuration loader for Vanguard."""

from __future__ import annotations

from dataclasses import dataclass, field
import pathlib
import tomllib
from typing import Any


VANGUARD_ROOT = pathlib.Path(__file__).resolve().parent.parent


@dataclass
class VanguardConfig:
    """Loaded manifest configuration for a Vanguard-verified repository.

    @satisfies REQ-VG-006
    """

    source_root: pathlib.Path
    config_path: pathlib.Path
    raw: dict[str, Any] = field(default_factory=dict)

    def section(self, name: str) -> dict[str, Any]:
        """Return a top-level TOML table as a dict.

        @satisfies REQ-VG-006
        """
        val = self.raw.get(name, {})
        return val if isinstance(val, dict) else {}

    @property
    def project_name(self) -> str:
        """Return the configured project name.

        @satisfies REQ-VG-006
        """
        return str(self.section("project").get("name", self.source_root.name))

    @property
    def toolchain_lock_file(self) -> str:
        """Return the relative path to toolchain.lock.

        @satisfies REQ-VG-006
        """
        return str(self.section("toolchain").get("lock_file", "verification/toolchain.lock"))

    @property
    def sysml(self) -> dict[str, Any]:
        """Return the [sysml] configuration section.

        @satisfies REQ-VG-006
        """
        return self.section("sysml")

    @property
    def traceability(self) -> dict[str, Any]:
        """Return the [traceability] configuration section.

        @satisfies REQ-VG-006
        """
        return self.section("traceability")

    @property
    def abi(self) -> dict[str, Any]:
        """Return the [abi] configuration section.

        @satisfies REQ-VG-006
        """
        return self.section("abi")

    @property
    def proofs(self) -> dict[str, Any]:
        """Return the [proofs] configuration section.

        @satisfies REQ-VG-006
        """
        return self.section("proofs")

    @property
    def format(self) -> dict[str, Any]:
        """Return the [format] configuration section.

        @satisfies REQ-VG-006
        """
        return self.section("format")

    @property
    def doxygen(self) -> dict[str, Any]:
        """Return the [doxygen] configuration section.

        @satisfies REQ-VG-006
        """
        return self.section("doxygen")

    @property
    def ste100(self) -> dict[str, Any]:
        """Return the [ste100] configuration section.

        @satisfies REQ-VG-006
        """
        return self.section("ste100")

    @property
    def coverage(self) -> dict[str, Any]:
        """Return the [coverage] configuration section.

        @satisfies REQ-VG-006
        """
        return self.section("coverage")

    @property
    def sanitizers(self) -> dict[str, Any]:
        """Return the [sanitizers] configuration section.

        @satisfies REQ-VG-006
        """
        return self.section("sanitizers")

    @property
    def dag(self) -> dict[str, Any]:
        """Return the [dag] configuration section.

        @satisfies REQ-VG-006
        """
        return self.section("dag")

    @property
    def hooks(self) -> dict[str, Any]:
        """Return the [hooks] configuration section.

        @satisfies REQ-VG-006
        """
        return self.section("hooks")


def load_config(source_root: pathlib.Path, config_path: pathlib.Path | None = None) -> VanguardConfig:
    """Load vanguard.toml from source_root or an explicit config_path.

    @satisfies REQ-VG-006
    """
    resolved_root = source_root.resolve()
    target = config_path.resolve() if config_path is not None else resolved_root / "vanguard.toml"
    if not target.is_file():
        raise RuntimeError(f"Missing Vanguard configuration file: {target}")
    raw = tomllib.loads(target.read_text(encoding="utf-8"))
    return VanguardConfig(source_root=resolved_root, config_path=target, raw=raw)
