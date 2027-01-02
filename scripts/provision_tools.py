#!/usr/bin/env python3
"""Provision verification tools into VANGUARD_TOOLS_DIR and optionally write toolchain.lock."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import urllib.request

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_TOOLS_DIR = REPO_ROOT / ".cache" / "verify-tools"
DEFAULT_LOCK_PATH = REPO_ROOT / "verification" / "toolchain.lock"

Z3_SOLVER_VERSION = "4.13.4.0"
TLC_VERSION = "1.7.4"
TLC_JAR_URL = f"https://github.com/tlaplus/tlaplus/releases/download/v{TLC_VERSION}/tla2tools.jar"
TLC_JAR_SHA256 = "936a262061c914694dfd669a543be24573c45d5aa0ff20a8b96b23d01e050e88"


def sha256_file(path: pathlib.Path) -> str:
    """Compute SHA-256 hex digest of a file.

    @satisfies REQ-VG-001-02
    """
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def first_line(cmd: list[str]) -> str:
    """Run a command and return its first stdout or stderr line.

    @satisfies REQ-VG-001-02
    """
    proc = subprocess.run(cmd, capture_output=True, text=True, check=True)
    text = (proc.stdout or proc.stderr).strip()
    return text.splitlines()[0].strip() if text else ""


def ensure_symlink(target: pathlib.Path, link_path: pathlib.Path) -> None:
    """Create or update a symlink at link_path pointing to target.

    @satisfies REQ-VG-001-02
    """
    link_path.parent.mkdir(parents=True, exist_ok=True)
    if link_path.is_symlink() or link_path.exists():
        link_path.unlink()
    link_path.symlink_to(target.resolve())


def provision_syster(tools_dir: pathlib.Path) -> dict[str, str]:
    """Symlink the installed syster binary into tools_dir/bin/syster.

    @satisfies REQ-VG-001-02
    """
    syster_raw = shutil.which("syster")
    if not syster_raw:
        raise RuntimeError("syster not found on PATH. Install syster before running provision_tools.py.")
    syster_src = pathlib.Path(syster_raw).resolve()
    syster_dst = tools_dir / "bin" / "syster"
    ensure_symlink(syster_src, syster_dst)
    version = first_line([str(syster_dst), "--version"])
    sha = sha256_file(syster_dst.resolve())
    print(f"[OK] syster: {version} ({sha[:12]}...)")
    return {
        "executable": "${VANGUARD_TOOLS_DIR}/bin/syster",
        "version": version,
        "sha256": sha,
    }


def provision_z3(tools_dir: pathlib.Path, force: bool) -> dict[str, str]:
    """Create a Python venv with z3-solver and return its toolchain.lock entry.

    @satisfies REQ-VG-001-02
    """
    venv_dir = tools_dir / "z3-venv"
    venv_py = venv_dir / "bin" / "python"
    if force and venv_dir.exists():
        shutil.rmtree(venv_dir)
    if not venv_py.exists():
        print(f"Creating Z3 virtualenv at {venv_dir} ...")
        subprocess.run([sys.executable, "-m", "venv", str(venv_dir)], check=True)
        install_spec = f"z3-solver=={Z3_SOLVER_VERSION}"
        proc = subprocess.run([str(venv_py), "-m", "pip", "install", install_spec], text=True)
        if proc.returncode != 0:
            print(f"Pinned {install_spec} unavailable; installing latest z3-solver ...", file=sys.stderr)
            subprocess.run([str(venv_py), "-m", "pip", "install", "z3-solver"], check=True)

    probe = subprocess.run(
        [
            str(venv_py),
            "-c",
            (
                "import pathlib, z3; "
                "pkg = pathlib.Path(z3.__file__).resolve().parent; "
                "libs = sorted(pkg.glob('lib/libz3.*')); "
                "print(z3.get_version_string()); "
                "print(libs[0] if libs else '')"
            ),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    lines = [line.strip() for line in probe.stdout.splitlines() if line.strip()]
    if len(lines) < 2 or not lines[1]:
        raise RuntimeError(f"Could not locate libz3 shared library in {venv_dir}")
    version = lines[0]
    lib_path = pathlib.Path(lines[1]).resolve()
    rel_lib = lib_path.relative_to(tools_dir.resolve()).as_posix()
    sha = sha256_file(lib_path)
    print(f"[OK] z3: {version} ({sha[:12]}...)")
    return {
        "python": "${VANGUARD_TOOLS_DIR}/z3-venv/bin/python",
        "lib_path": f"${{VANGUARD_TOOLS_DIR}}/{rel_lib}",
        "version": version,
        "sha256": sha,
    }


def provision_tlc(tools_dir: pathlib.Path, force: bool) -> dict[str, str]:
    """Download tla2tools.jar, symlink java, and return the TLC toolchain.lock entry.

    @satisfies REQ-VG-001-02
    """
    java_raw = shutil.which("java")
    if not java_raw:
        raise RuntimeError("java not found on PATH. Install OpenJDK before running provision_tools.py.")
    java_dst = tools_dir / "bin" / "java"
    ensure_symlink(pathlib.Path(java_raw), java_dst)

    jar_dst = tools_dir / "tlc" / "tla2tools.jar"
    jar_dst.parent.mkdir(parents=True, exist_ok=True)
    if force and jar_dst.exists():
        jar_dst.unlink()
    if not jar_dst.exists():
        print(f"Downloading {TLC_JAR_URL} -> {jar_dst} ...")
        with urllib.request.urlopen(TLC_JAR_URL, timeout=30) as resp, jar_dst.open("wb") as out:
            shutil.copyfileobj(resp, out)

    sha = sha256_file(jar_dst)
    if TLC_JAR_SHA256 and sha != TLC_JAR_SHA256:
        raise RuntimeError(f"tla2tools.jar SHA-256 mismatch: expected {TLC_JAR_SHA256}, got {sha}")

    help_proc = subprocess.run(
        [str(java_dst), "-cp", str(jar_dst), "tlc2.TLC", "-help"],
        capture_output=True,
        text=True,
    )
    help_text = help_proc.stdout + "\n" + help_proc.stderr
    ver_match = re.search(r"Version\s+([0-9][0-9A-Za-z._-]*)", help_text)
    version = ver_match.group(1) if ver_match else TLC_VERSION
    if f"Version {version}" not in help_text:
        raise RuntimeError(f"Could not detect TLC version from -help output:\n{help_text[:400]}")
    print(f"[OK] tlc: {version} ({sha[:12]}...)")
    return {
        "java": "${VANGUARD_TOOLS_DIR}/bin/java",
        "jar": "${VANGUARD_TOOLS_DIR}/tlc/tla2tools.jar",
        "version": version,
        "sha256": sha,
    }


def main(argv: list[str] | None = None) -> int:
    """Implement main.

    @satisfies REQ-VG-001-02
    """
    parser = argparse.ArgumentParser(description="Provision Vanguard self-verification tools")
    parser.add_argument(
        "--tools-dir",
        type=pathlib.Path,
        default=pathlib.Path(os.environ.get("VANGUARD_TOOLS_DIR", str(DEFAULT_TOOLS_DIR))),
    )
    parser.add_argument("--lock-file", type=pathlib.Path, default=DEFAULT_LOCK_PATH)
    parser.add_argument("--write-lock", action="store_true", help="Write verification/toolchain.lock")
    parser.add_argument("--force", action="store_true", help="Re-provision existing venv and jar")
    args = parser.parse_args(argv)

    tools_dir = args.tools_dir.resolve()
    tools_dir.mkdir(parents=True, exist_ok=True)

    tools = {
        "sysml_validator": provision_syster(tools_dir),
        "z3": provision_z3(tools_dir, args.force),
        "tlc": provision_tlc(tools_dir, args.force),
    }

    if args.write_lock:
        lock_payload = {
            "schema_version": 1,
            "tools_dir_env": "VANGUARD_TOOLS_DIR",
            "tools": tools,
        }
        args.lock_file.parent.mkdir(parents=True, exist_ok=True)
        args.lock_file.write_text(json.dumps(lock_payload, indent=2) + "\n", encoding="utf-8")
        print(f"[OK] Wrote {args.lock_file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
