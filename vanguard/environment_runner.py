"""Disposable non-privileged offline OCI container runner for Podman and Docker."""

from __future__ import annotations

import os
import pathlib
import shutil
import subprocess
import tempfile
import uuid
from typing import Any

from .config import VanguardConfig
from .environment_identity import detect_runtime_capabilities, validate_image_ref
from .environment_workspace import authorise_device_mounts

_FORBIDDEN_HOST_MOUNTS = ("docker.sock", "podman.sock", ".ssh", ".aws", ".gnupg")


def check_nesting_and_policy(
    config: VanguardConfig,
    *,
    force_container: bool = False,
) -> tuple[bool, str]:
    """Reject recursive container launches and enforce container-only release policy.

    @satisfies REQ-VG-017-04
    """
    if os.environ.get("VANGUARD_IN_CONTAINER") == "1":
        return False, "RECURSIVE_CONTAINER: refusing to launch a container inside an active container."
    env_cfg = config.environment
    provider = str(env_cfg.get("provider", "native"))
    require_oci = bool(env_cfg.get("require_for_release", False)) or force_container
    if require_oci and provider != "oci":
        return False, "SILENT_FALLBACK_BLOCKED: policy requires OCI container execution, not native."
    if provider == "oci":
        ok_img, img_err = validate_image_ref(str(env_cfg.get("image", "")))
        if not ok_img:
            return False, f"UNPINNED_IMAGE: {img_err}"
    return True, ""


def _append_resource_flags(cmd: list[str], resources: dict[str, Any]) -> None:
    """Append CPU, metric SI memory byte, and PID limit flags when configured.

    @satisfies REQ-VG-017-03
    """
    cpus = resources.get("cpus")
    if isinstance(cpus, int) and cpus > 0:
        cmd.extend(["--cpus", str(cpus)])
    mem_bytes = resources.get("memory_bytes")
    if isinstance(mem_bytes, int) and mem_bytes > 0:
        cmd.extend(["--memory", f"{mem_bytes}b"])
    pids = resources.get("pids_limit")
    if isinstance(pids, int) and pids > 0:
        cmd.extend(["--pids-limit", str(pids)])


def build_container_args(
    config: VanguardConfig,
    inner_args: list[str],
    run_id: str,
    dirs: dict[str, pathlib.Path],
) -> list[str]:
    """Construct a fail-closed Podman or Docker argument array with zero host secrets.

    @satisfies REQ-VG-017-03
    """
    env_cfg = config.environment
    runtime = str(env_cfg.get("runtime", "podman"))
    image = str(env_cfg.get("image", ""))
    src_mount = str(dirs["source"].resolve())
    out_mount = str(dirs["output"].resolve())
    tmp_mount = str(dirs["tmp"].resolve())
    for forbidden in _FORBIDDEN_HOST_MOUNTS:
        if forbidden in src_mount or forbidden in out_mount:
            raise RuntimeError(f"Refusing to mount sensitive host path containing '{forbidden}'.")
    cmd = [
        runtime,
        "run",
        "--rm",
        "--pull=never",
        "--network=none",
        "--read-only",
        "--security-opt",
        "no-new-privileges",
        "--label",
        f"vanguard.run_id={run_id}",
        "--workdir",
        "/work",
        "-e",
        "VANGUARD_IN_CONTAINER=1",
        "-e",
        "CCACHE_DISABLE=1",
        "-e",
        "PYTHONDONTWRITEBYTECODE=1",
        "-e",
        "TMPDIR=/tmp/vanguard",
        "-e",
        "HOME=/tmp/vanguard/home",
        "-v",
        f"{src_mount}:/work:ro",
        "-v",
        f"{out_mount}:/out:rw",
        "-v",
        f"{tmp_mount}:/tmp/vanguard:rw",
    ]
    if runtime == "podman":
        cmd.extend(["--userns=keep-id:uid=65532,gid=65532", "--security-opt", "label=disable"])
    resources = env_cfg.get("resources", {}) if isinstance(env_cfg.get("resources"), dict) else {}
    _append_resource_flags(cmd, resources)
    cmd.extend(authorise_device_mounts(env_cfg))
    cmd.append(image)
    cmd.extend(inner_args)
    return cmd


def classify_runtime_fault(
    returncode: int,
    stderr: str,
    *,
    timed_out: bool = False,
    missing_runtime: bool = False,
) -> str:
    """Classify a non-zero container execution result into a stable fault label.

    @satisfies REQ-VG-017-05
    """
    if missing_runtime:
        return "MISSING_RUNTIME"
    if timed_out:
        return "TIMEOUT"
    if returncode == 137 or "oom" in stderr.lower():
        return "OOM"
    if returncode in (130, 143, -2, -15):
        return "CANCELLED"
    if returncode != 0:
        return "GATE_FAILED"
    return "PASS"


def cleanup_run_resources(runtime: str, run_id: str, run_dir: pathlib.Path | None) -> None:
    """Remove only the container and temporary directory owned by run_id.

    @satisfies REQ-VG-017-05
    """
    binary = shutil.which(runtime)
    if binary:
        subprocess.run(
            [binary, "rm", "-f", "--filter", f"label=vanguard.run_id={run_id}"],
            capture_output=True,
            text=True,
        )
    if run_dir is not None and run_dir.exists():
        shutil.rmtree(run_dir, ignore_errors=True)


def run_in_container(
    config: VanguardConfig,
    inner_args: list[str],
    output_dir: pathlib.Path,
    *,
    timeout_s: float = 300.0,
) -> tuple[int, dict[str, Any]]:
    """Execute inner Vanguard arguments inside a disposable offline container and propagate exit.

    @satisfies REQ-VG-017-05
    """
    ok, reason = check_nesting_and_policy(config, force_container=True)
    if not ok:
        return 1, {"status": "BLOCKED", "fault": "POLICY_REJECTED", "detail": reason}
    runtime = str(config.environment.get("runtime", "podman"))
    rt_info = detect_runtime_capabilities(runtime)
    if not rt_info["available"]:
        return 1, {"status": "BLOCKED", "fault": "MISSING_RUNTIME", "detail": rt_info["reason"]}
    run_id = uuid.uuid4().hex
    tmp_root = pathlib.Path(tempfile.mkdtemp(prefix=f"vanguard-oci-{run_id[:8]}-"))
    (tmp_root / "home").mkdir(exist_ok=True)
    try:
        out_resolved = output_dir.resolve()
        out_resolved.mkdir(parents=True, exist_ok=True)
        cmd = build_container_args(
            config,
            inner_args,
            run_id,
            {"source": config.source_root, "output": out_resolved, "tmp": tmp_root},
        )
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_s)
        except subprocess.TimeoutExpired as exc:
            stderr = str(exc.stderr or "")
            return 124, {"status": "FAIL", "fault": "TIMEOUT", "run_id": run_id, "stderr": stderr[-800:]}
        fault = classify_runtime_fault(proc.returncode, proc.stderr or "")
        return proc.returncode, {
            "status": "PASS" if proc.returncode == 0 else "FAIL",
            "fault": fault,
            "run_id": run_id,
            "runtime": runtime,
            "returncode": proc.returncode,
            "stdout": (proc.stdout or "")[-4000:],
            "stderr": (proc.stderr or "")[-800:],
        }
    finally:
        cleanup_run_resources(runtime, run_id, tmp_root)
