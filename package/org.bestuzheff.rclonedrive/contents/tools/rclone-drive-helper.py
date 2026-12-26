#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Helper for the Rclone Google Drive Plasma widget.

Collects the state of the rclone-bisync systemd user service/timer, parses rclone
stats from the user journal, caches Google Drive quota in the background and
executes widget actions.

Only the Python standard library is used.
"""

from __future__ import annotations

import argparse
import fcntl
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from collections import OrderedDict
from pathlib import Path
from typing import Any

DEFAULT_SERVICE = "rclone-bisync.service"
DEFAULT_TIMER = "rclone-bisync.timer"
DEFAULT_QUOTA_TTL = 300
JOURNAL_LIMIT = 1200

SERVICE_PROPS = [
    "Id",
    "LoadState",
    "ActiveState",
    "SubState",
    "Result",
    "ExecMainStatus",
    "ExecMainStartTimestamp",
    "ExecMainExitTimestamp",
    "ActiveEnterTimestamp",
    "InactiveEnterTimestamp",
    "InvocationID",
    "ExecStart",
]
TIMER_PROPS = [
    "Id",
    "LoadState",
    "ActiveState",
    "SubState",
    "UnitFileState",
    "LastTriggerUSec",
    "NextElapseUSecRealtime",
]
RUNNING_STATES = {"active", "activating", "reloading", "refreshing", "deactivating"}
FAILURE_RESULTS = {
    "exit-code",
    "signal",
    "core-dump",
    "timeout",
    "watchdog",
    "start-limit-hit",
    "resources",
    "oom-kill",
}

ACTION_NAMES = (
    "sync",
    "pause",
    "resume",
    "refresh",
    "open-folder",
    "open-app",
    "logs",
)

ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")
LEVEL_RE = re.compile(
    r"^\s*(DEBUG|INFO|NOTICE|WARNING|ERROR|CRITICAL|FATAL)(?:\+\d+)?\s*:\s?",
    re.IGNORECASE,
)

TRANSFER_BYTES_RE = re.compile(
    r"^Transferred:\s*(?P<done>[\d.]+)\s*(?P<dunit>[KMGTPE]?i?B)\s*/\s*"
    r"(?P<total>[\d.]+)\s*(?P<tunit>[KMGTPE]?i?B),\s*"
    r"(?P<pct>\d+%|-),\s*(?P<speed>[\d.]+|-)\s*(?P<sunit>[KMGTPE]?i?B)/s,\s*"
    r"ETA\s+(?P<eta>[^,\n]+)",
    re.MULTILINE,
)
TRANSFER_FILES_RE = re.compile(
    r"^Transferred:\s*(\d+)\s*/\s*(\d+),\s*(\d+%|-)\s*$", re.MULTILINE
)
CHECKS_RE = re.compile(
    r"^Checks:\s*(\d+)\s*/\s*(\d+),\s*(\d+%|-)(?:,\s*Listed\s+(\d+))?\s*$",
    re.MULTILINE,
)
DELETED_RE = re.compile(
    r"^Deleted:\s*(\d+)\s*\(files\),\s*(\d+)\s*\(dirs\),\s*"
    r"([\d.]+)\s*([KMGTPE]?i?B)\s*\(freed\)\s*$",
    re.MULTILINE,
)
ELAPSED_RE = re.compile(r"^Elapsed time:\s+(\S+)", re.MULTILINE)
ERRORS_RE = re.compile(r"^Errors:\s+(\d+)", re.MULTILINE)

DURATION_PART_RE = re.compile(r"(\d+(?:\.\d+)?)(ns|us|µs|μs|ms|s|m|h)")
DURATION_FACTORS = {
    "ns": 1e-9,
    "us": 1e-6,
    "µs": 1e-6,
    "μs": 1e-6,
    "ms": 1e-3,
    "s": 1.0,
    "m": 60.0,
    "h": 3600.0,
}
SIZE_FACTORS = {
    "b": 1.0,
    "byte": 1.0,
    "bytes": 1.0,
    "kb": 1000.0,
    "mb": 1000.0**2,
    "gb": 1000.0**3,
    "tb": 1000.0**4,
    "pb": 1000.0**5,
    "eb": 1000.0**6,
    "kib": 1024.0,
    "mib": 1024.0**2,
    "gib": 1024.0**3,
    "tib": 1024.0**4,
    "pib": 1024.0**5,
    "eib": 1024.0**6,
}
STATS_KEYS = (
    "bytesDone",
    "bytesTotal",
    "bytesPercent",
    "speedBytes",
    "etaSeconds",
    "filesDone",
    "filesTotal",
    "filesPercent",
    "checksDone",
    "checksTotal",
    "checksPercent",
    "listed",
    "deletedFiles",
    "deletedDirs",
    "freedBytes",
    "elapsedSeconds",
    "errors",
    "progressPercent",
    "transferredAny",
)


# ---------------------------------------------------------------------------
# Small utilities


def now_ms() -> int:
    return int(time.time() * 1000)


def compact(text: str, limit: int = 400) -> str:
    value = " ".join(str(text or "").split())
    return value[:limit]


def sanitize(text: str) -> str:
    return compact(ANSI_RE.sub("", str(text or "")), limit=600)


def short_error(text: str, limit: int = 350) -> str:
    return compact(text, limit=limit)


def parse_systemd_timestamp(value: str | None) -> int | None:
    if not value:
        return None
    value = value.strip()
    if value in ("", "n/a", "0", "@0"):
        return None
    if value.startswith("@"):
        try:
            return int(round(float(value[1:]) * 1000))
        except ValueError:
            return None
    return None


def parse_percent(value: str | None) -> int | None:
    if value is None:
        return None
    value = value.strip()
    if not value or value == "-":
        return None
    if value.endswith("%"):
        value = value[:-1]
    try:
        return int(value)
    except ValueError:
        return None


def parse_go_duration(value: str | None) -> float | None:
    if value is None:
        return None
    text = value.strip()
    if not text or text in ("-", "off", "n/a"):
        return None
    total = 0.0
    pos = 0
    for match in DURATION_PART_RE.finditer(text):
        if match.start() != pos:
            return None
        total += float(match.group(1)) * DURATION_FACTORS[match.group(2)]
        pos = match.end()
    if pos != len(text):
        return None
    return total


def parse_size(amount: str | None, unit: str | None) -> float | None:
    if amount is None or unit is None:
        return None
    factor = SIZE_FACTORS.get(unit.lower())
    if factor is None:
        return None
    try:
        return float(amount) * factor
    except ValueError:
        return None


def normalize_unit(value: str | None, suffix: str) -> str:
    name = (value or "").strip()
    if not name:
        name = DEFAULT_SERVICE if suffix == ".service" else DEFAULT_TIMER
    if not name.endswith(suffix):
        name += suffix
    return name


def normalize_remote(value: str | None) -> str:
    remote = (value or "").strip()
    if not remote:
        return ""
    if ":" in remote:
        remote = remote.split(":", 1)[0].strip()
    return remote.lstrip("/")


def resolve_cache_dir(value: str | None) -> Path:
    if value and value.strip():
        return Path(value.strip()).expanduser()
    base = os.environ.get("XDG_CACHE_HOME")
    if base:
        return Path(base).expanduser() / "rclone-drive-widget"
    return Path.home() / ".cache" / "rclone-drive-widget"


def clamp_ttl(value: Any) -> int:
    try:
        ttl = int(value)
    except (TypeError, ValueError):
        ttl = DEFAULT_QUOTA_TTL
    return max(30, ttl)


# ---------------------------------------------------------------------------
# Subprocess helpers


def run_command(
    cmd: list[str], timeout: float = 5.0
) -> tuple[int, str, str, str]:
    """Return (returncode, stdout, stderr, launch/run error)."""
    try:
        completed = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except FileNotFoundError:
        return 127, "", "", f"команда не найдена: {cmd[0]}"
    except subprocess.TimeoutExpired:
        return 124, "", "", f"команда {cmd[0]} не завершилась за {timeout:g} с"
    except OSError as exc:
        return 1, "", "", f"{cmd[0]}: {exc}"
    return completed.returncode, completed.stdout or "", completed.stderr or "", ""


def spawn_detached(cmd: list[str]) -> tuple[bool, str]:
    try:
        subprocess.Popen(
            cmd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            close_fds=True,
        )
    except OSError as exc:
        return False, str(exc)
    return True, ""


def systemctl_show(
    unit: str, props: list[str], timeout: float = 4.0
) -> tuple[dict[str, str] | None, str]:
    cmd = ["systemctl", "--user", "show", unit, "--timestamp=unix", "--no-pager"]
    for prop in props:
        cmd.extend(["-p", prop])
    rc, out, err, run_err = run_command(cmd, timeout=timeout)
    if run_err:
        return None, run_err
    if rc != 0:
        return None, short_error(err or out) or f"systemctl завершился с кодом {rc}"
    result: dict[str, str] = {}
    for line in out.splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            result[key] = value
    if not result:
        return None, "systemctl не вернул свойства юнита"
    return result, ""


def get_timer_schedule(timer: str) -> dict[str, Any]:
    cmd = [
        "systemctl",
        "--user",
        "list-timers",
        "--all",
        "--output=json",
        "--no-pager",
        timer,
    ]
    rc, out, _err, run_err = run_command(cmd, timeout=4.0)
    if run_err or rc != 0:
        return {}
    text = out.strip()
    if not text:
        return {}
    try:
        data = json.loads(text)
    except ValueError:
        return {}
    if isinstance(data, dict):
        data = [data]
    if not isinstance(data, list):
        return {}
    for item in data:
        if isinstance(item, dict) and item.get("unit") == timer:
            return item
    return {}


# ---------------------------------------------------------------------------
# rclone unit / journal parsing


def parse_exec_start(exec_start: str | None) -> list[str]:
    if not exec_start:
        return []
    match = re.search(r"argv\[\]=(.*?)\s*;\s*ignore_errors=", exec_start, re.DOTALL)
    if not match:
        return []
    try:
        return shlex.split(match.group(1))
    except ValueError:
        return match.group(1).split()


def detect_paths(exec_start: str | None) -> tuple[str, str]:
    """Best-effort detection of the rclone remote and local folder from ExecStart."""
    argv = parse_exec_start(exec_start)
    if not argv:
        return "", ""
    commands = {"bisync", "sync", "copy", "move", "check", "mount", "serve"}
    positional = [
        token
        for token in argv[1:]
        if token and not token.startswith("-") and token.lower() not in commands
    ]
    remote = ""
    remote_index = -1
    remote_re = re.compile(r"^([^/\\:]+):(.*)$")
    for index, token in enumerate(positional):
        match = remote_re.match(token)
        if match:
            remote = match.group(1)
            remote_index = index
            break
    local = ""
    if remote_index >= 0:
        if remote_index > 0:
            local = positional[remote_index - 1]
        elif len(positional) > 1:
            local = positional[1]
    if local:
        local = os.path.expanduser(local.replace("%h", str(Path.home())))
        if not os.path.isabs(local):
            local = os.path.join(str(Path.home()), local)
        local = os.path.normpath(local)
    return remote, local


def resolve_paths(
    args: argparse.Namespace, exec_start: str | None = None
) -> tuple[str, str, str]:
    """Return (remote, local folder, ExecStart)."""
    if exec_start is None:
        service = normalize_unit(args.service, ".service")
        props, _ = systemctl_show(service, ["ExecStart"])
        exec_start = props.get("ExecStart", "") if props else ""
    detected_remote, detected_folder = detect_paths(exec_start)
    configured_remote = normalize_remote(args.remote)
    remote = configured_remote or detected_remote
    folder = (args.folder or "").strip() or detected_folder
    if folder:
        folder = os.path.expanduser(folder.replace("%h", str(Path.home())))
        if not os.path.isabs(folder):
            folder = os.path.join(str(Path.home()), folder)
        folder = os.path.normpath(folder)
    return remote, folder, exec_start or ""


def decode_message(raw: Any) -> str:
    if isinstance(raw, list):
        try:
            return bytes(raw).decode("utf-8", "replace")
        except (TypeError, ValueError):
            return ""
    if raw is None:
        return ""
    return str(raw)


def read_journal(service: str, limit: int = JOURNAL_LIMIT) -> tuple[list[dict[str, Any]], str]:
    cmd = [
        "journalctl",
        "--user",
        "-u",
        service,
        "-n",
        str(limit),
        "-o",
        "json",
        "--no-pager",
    ]
    rc, out, err, run_err = run_command(cmd, timeout=8.0)
    if run_err:
        return [], run_err
    if rc != 0:
        return [], short_error(err or out) or f"journalctl завершился с кодом {rc}"
    records: list[dict[str, Any]] = []
    for line in out.splitlines():
        line = line.strip()
        if not line or not line.startswith("{"):
            continue
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict):
            records.append(entry)
    return records, ""


def parse_stats_block(text: str) -> dict[str, Any]:
    """Parse one rclone multi-line stats block; only fields present are returned."""
    parsed: dict[str, Any] = {}

    byte_matches = list(TRANSFER_BYTES_RE.finditer(text))
    if byte_matches:
        match = byte_matches[-1]
        speed = None
        if match.group("speed") != "-":
            speed = parse_size(match.group("speed"), match.group("sunit"))
        parsed.update(
            {
                "bytesDone": parse_size(match.group("done"), match.group("dunit")),
                "bytesTotal": parse_size(match.group("total"), match.group("tunit")),
                "bytesPercent": parse_percent(match.group("pct")),
                "speedBytes": speed,
                "etaSeconds": parse_go_duration(match.group("eta")),
            }
        )

    file_matches = list(TRANSFER_FILES_RE.finditer(text))
    if file_matches:
        match = file_matches[-1]
        parsed.update(
            {
                "filesDone": int(match.group(1)),
                "filesTotal": int(match.group(2)),
                "filesPercent": parse_percent(match.group(3)),
            }
        )

    check_matches = list(CHECKS_RE.finditer(text))
    if check_matches:
        match = check_matches[-1]
        parsed.update(
            {
                "checksDone": int(match.group(1)),
                "checksTotal": int(match.group(2)),
                "checksPercent": parse_percent(match.group(3)),
                "listed": int(match.group(4)) if match.group(4) is not None else None,
            }
        )

    deleted_matches = list(DELETED_RE.finditer(text))
    if deleted_matches:
        match = deleted_matches[-1]
        parsed.update(
            {
                "deletedFiles": int(match.group(1)),
                "deletedDirs": int(match.group(2)),
                "freedBytes": parse_size(match.group(3), match.group(4)),
            }
        )

    elapsed_matches = list(ELAPSED_RE.finditer(text))
    if elapsed_matches:
        parsed["elapsedSeconds"] = parse_go_duration(elapsed_matches[-1].group(1))

    errors_matches = list(ERRORS_RE.finditer(text))
    if errors_matches:
        parsed["errors"] = int(errors_matches[-1].group(1))

    return parsed


def finalize_stats(stats: dict[str, Any] | None) -> dict[str, Any] | None:
    if not stats:
        return None
    out: dict[str, Any] = {key: stats.get(key) for key in STATS_KEYS}
    progress = None
    bytes_total = out.get("bytesTotal")
    bytes_done = out.get("bytesDone")
    files_total = out.get("filesTotal")
    files_done = out.get("filesDone")
    checks_total = out.get("checksTotal")
    checks_done = out.get("checksDone")
    if bytes_total and bytes_done is not None:
        progress = out.get("bytesPercent")
        if progress is None:
            progress = bytes_done / bytes_total * 100.0
    elif files_total and files_done is not None:
        progress = out.get("filesPercent")
        if progress is None:
            progress = files_done / files_total * 100.0
    elif checks_total and checks_done is not None:
        progress = out.get("checksPercent")
        if progress is None:
            progress = checks_done / checks_total * 100.0
    if progress is not None:
        out["progressPercent"] = max(0.0, min(100.0, float(progress)))
    out["transferredAny"] = bool(
        (out.get("filesDone") or 0) > 0 or (out.get("bytesDone") or 0) > 0
    )
    return out


def select_invocation(
    records: list[dict[str, Any]], invocation_id: str
) -> list[dict[str, Any]]:
    if invocation_id:
        return [
            record
            for record in records
            if record.get("_SYSTEMD_INVOCATION_ID") == invocation_id
        ]
    groups: "OrderedDict[str, list[dict[str, Any]]]" = OrderedDict()
    for record in records:
        inv = record.get("_SYSTEMD_INVOCATION_ID")
        if inv:
            groups.setdefault(str(inv), []).append(record)
    return list(groups.values())[-1] if groups else []


def extract_run_info(
    records: list[dict[str, Any]], invocation_id: str
) -> dict[str, Any]:
    selected = select_invocation(records, invocation_id)
    success = False
    errors: list[str] = []
    notices: list[str] = []
    stats: dict[str, Any] = {}
    first_at: int | None = None
    last_at: int | None = None

    for record in selected:
        try:
            timestamp = int(str(record.get("__REALTIME_TIMESTAMP", "0"))) // 1000
        except ValueError:
            timestamp = 0
        if timestamp > 0:
            if first_at is None:
                first_at = timestamp
            last_at = timestamp

        text = ANSI_RE.sub("", decode_message(record.get("MESSAGE"))).replace("\r", "")
        cleaned_lines: list[str] = []
        for raw_line in text.splitlines():
            match = LEVEL_RE.match(raw_line)
            level = ""
            if match:
                level = match.group(1).upper()
                plain = raw_line[match.end() :].strip()
            else:
                plain = raw_line.strip()
            cleaned_lines.append(plain)
            if not plain:
                continue
            low = plain.lower()
            if "bisync successful" in low:
                success = True
            if level in ("ERROR", "CRITICAL", "FATAL") or low.startswith(
                ("bisync critical error", "fatal error")
            ):
                errors.append(plain)
            elif level == "NOTICE":
                notices.append(plain)
            elif "bisync critical error" in low:
                errors.append(plain)

        block = "\n".join(cleaned_lines)
        if "Transferred:" in block and (
            "Checks:" in block or "Elapsed time:" in block or "ETA" in block
        ):
            parsed = parse_stats_block(block)
            if parsed:
                stats.update(parsed)

    error = ""
    if errors:
        error = sanitize(errors[-1])
    elif notices:
        error = sanitize(notices[-1])

    return {
        "success": success,
        "error": error,
        "notices": notices,
        "stats": finalize_stats(stats),
        "firstAt": first_at,
        "lastAt": last_at,
        "recordCount": len(selected),
    }


def build_run_state(
    props: dict[str, str], records: list[dict[str, Any]], now: int
) -> tuple[dict[str, Any], dict[str, Any] | None, dict[str, Any] | None]:
    service_name = props.get("Id") or ""
    load_state = props.get("LoadState", "") or "not-found"
    active_state = props.get("ActiveState", "") or "inactive"
    sub_state = props.get("SubState", "") or "dead"
    result = props.get("Result", "") or ""
    exit_raw = (props.get("ExecMainStatus", "") or "").strip()
    exit_code = int(exit_raw) if re.fullmatch(r"-?\d+", exit_raw) else None
    invocation_id = props.get("InvocationID", "") or ""
    running = active_state in RUNNING_STATES
    failed = active_state == "failed" or (
        not running and result in FAILURE_RESULTS
    )

    info = extract_run_info(records, invocation_id)
    stats = info["stats"]
    started = (
        parse_systemd_timestamp(props.get("ExecMainStartTimestamp"))
        or parse_systemd_timestamp(props.get("ActiveEnterTimestamp"))
        or info["firstAt"]
    )
    finished = None
    if not running:
        finished = (
            parse_systemd_timestamp(props.get("ExecMainExitTimestamp"))
            or parse_systemd_timestamp(props.get("InactiveEnterTimestamp"))
            or info["lastAt"]
        )

    has_run = bool(
        invocation_id or started is not None or finished is not None or stats
    )
    current: dict[str, Any] | None = None
    last: dict[str, Any] | None = None

    if running:
        duration_ms = max(0, now - started) if started is not None else None
        current = {
            "startedAt": started,
            "durationMs": duration_ms,
            "stats": stats,
        }
    elif load_state == "loaded" and has_run:
        status = "failed" if failed else "success"
        error = info["error"] if failed else ""
        if status == "failed":
            summary = error or "Bisync failed"
        elif info["success"]:
            summary = "Bisync successful"
        else:
            summary = ""
        duration_ms = None
        if stats and stats.get("elapsedSeconds") is not None:
            duration_ms = int(round(float(stats["elapsedSeconds"]) * 1000))
        elif started is not None and finished is not None and finished >= started:
            duration_ms = finished - started
        last = {
            "status": status,
            "summary": summary,
            "error": error,
            "startedAt": started,
            "finishedAt": finished,
            "durationMs": duration_ms,
            "stats": stats,
        }

    service = {
        "name": service_name,
        "loadState": load_state,
        "activeState": active_state,
        "subState": sub_state,
        "result": result,
        "exitCode": exit_code,
        "running": running,
        "failed": failed,
        "startedAt": started,
        "finishedAt": finished,
        "invocationId": invocation_id,
    }
    return service, current, last


# ---------------------------------------------------------------------------
# Timer, quota and features


def build_timer(
    timer: str, props: dict[str, str] | None, schedule: dict[str, Any]
) -> dict[str, Any]:
    props = props or {}
    load_state = props.get("LoadState", "") or "not-found"
    active_state = props.get("ActiveState", "") or "inactive"
    available = load_state == "loaded"
    active = available and active_state == "active"
    next_at: int | None = None
    if active:
        raw_next = schedule.get("next")
        if isinstance(raw_next, (int, float)) and raw_next > 0:
            next_at = int(raw_next) // 1000
        else:
            next_at = parse_systemd_timestamp(props.get("NextElapseUSecRealtime"))
    last_at: int | None = None
    raw_last = schedule.get("last")
    if isinstance(raw_last, (int, float)) and raw_last > 0:
        last_at = int(raw_last) // 1000
    else:
        last_at = parse_systemd_timestamp(props.get("LastTriggerUSec"))
    return {
        "name": props.get("Id") or timer,
        "loadState": load_state,
        "available": available,
        "active": active,
        "enabled": (props.get("UnitFileState", "") or "")
        in ("enabled", "enabled-runtime"),
        "state": props.get("SubState", "") or "",
        "nextRunAt": next_at,
        "lastRunAt": last_at,
    }


def quota_cache_paths(cache_dir: Path, remote: str) -> tuple[Path, Path]:
    safe = re.sub(r"[^A-Za-z0-9_.-]+", "_", remote).strip("._") or "remote"
    safe = safe[:80]
    return cache_dir / f"quota-{safe}.json", cache_dir / f"quota-{safe}.lock"


def read_json_file(path: Path) -> Any:
    try:
        with path.open("r", encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return None


def write_json_private(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(path.parent, 0o700)
    except OSError:
        pass
    fd, tmp_name = tempfile.mkstemp(
        prefix=path.name + ".", suffix=".tmp", dir=str(path.parent)
    )
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False)
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def lock_state(lock_path: Path) -> bool | None:
    """Return True if held by another process, False if free, None if unavailable."""
    try:
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o600)
    except OSError:
        return None
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return True
    except OSError:
        return None
    else:
        fcntl.flock(fd, fcntl.LOCK_UN)
        return False
    finally:
        os.close(fd)


def acquire_lock(lock_path: Path) -> int | None:
    try:
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o600)
    except OSError:
        return None
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        os.close(fd)
        return None
    return fd


def fetch_quota(remote: str, timeout: float = 25.0) -> tuple[dict[str, int] | None, str]:
    rclone = shutil.which("rclone")
    if not rclone:
        return None, "rclone не найден в PATH"
    rc, out, err, run_err = run_command(
        [rclone, "about", f"{remote}:", "--json"], timeout=timeout
    )
    if run_err:
        return None, f"Не удалось получить квоту: {run_err}"
    if rc != 0:
        detail = short_error(err or out) or f"код {rc}"
        return None, f"rclone about: {detail}"
    try:
        parsed = json.loads(out)
    except ValueError:
        return None, "rclone about вернул некорректный JSON"
    if not isinstance(parsed, dict):
        return None, "rclone about вернул неожиданный ответ"
    data: dict[str, int] = {}
    for key in ("total", "used", "trashed", "other", "free"):
        raw = parsed.get(key, 0)
        if isinstance(raw, bool) or not isinstance(raw, (int, float)):
            data[key] = 0
        else:
            data[key] = max(0, int(raw))
    if data["total"] <= 0:
        return None, "Google Drive не сообщил общий объём хранилища"
    return data, ""


def spawn_quota_refresh(remote: str, cache_dir: Path, ttl: int) -> bool:
    cmd = [
        sys.executable,
        str(Path(__file__).resolve()),
        "--remote",
        remote,
        "--cache-dir",
        str(cache_dir),
        "--quota-ttl",
        str(ttl),
        "quota-refresh",
    ]
    ok, _ = spawn_detached(cmd)
    return ok


def refresh_quota_cache(remote: str, cache_dir: Path) -> None:
    remote = normalize_remote(remote)
    if not remote:
        return
    cache_path, lock_path = quota_cache_paths(cache_dir, remote)
    fd = acquire_lock(lock_path)
    if fd is None:
        return
    try:
        existing = read_json_file(cache_path)
        if not isinstance(existing, dict):
            existing = {}
        data, error = fetch_quota(remote)
        timestamp = now_ms()
        previous_data = existing.get("data")
        if data is None:
            data = previous_data if isinstance(previous_data, dict) else None
            updated_at = int(existing.get("updatedAt", 0) or 0) if data else 0
        else:
            updated_at = timestamp
        payload = {
            "updatedAt": updated_at,
            "checkedAt": timestamp,
            "data": data,
            "error": error,
        }
        write_json_private(cache_path, payload)
    finally:
        try:
            fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)


def load_quota(
    remote: str, ttl: int, cache_dir: Path, rclone_available: bool
) -> dict[str, Any]:
    result: dict[str, Any] = {
        "available": False,
        "refreshing": False,
        "error": "",
        "total": 0,
        "used": 0,
        "trashed": 0,
        "other": 0,
        "free": 0,
        "updatedAt": 0,
        "checkedAt": 0,
        "canRefresh": False,
        "remote": remote,
    }
    if not remote:
        result["error"] = "Remote rclone не определён"
        return result

    result["canRefresh"] = bool(rclone_available)
    cache_path, lock_path = quota_cache_paths(cache_dir, remote)
    cache = read_json_file(cache_path)
    if not isinstance(cache, dict):
        cache = {}
    data = cache.get("data")
    if isinstance(data, dict) and int(data.get("total", 0) or 0) > 0:
        result["available"] = True
        for key in ("total", "used", "trashed", "other", "free"):
            result[key] = max(0, int(data.get(key, 0) or 0))
    result["updatedAt"] = int(cache.get("updatedAt", 0) or 0)
    result["checkedAt"] = int(cache.get("checkedAt", 0) or 0)
    error = short_error(cache.get("error") or "", limit=240)

    current_time = now_ms()
    stale = not cache or (current_time - result["checkedAt"] > ttl * 1000)
    refreshing: bool | None = lock_state(lock_path)
    if refreshing is None:
        error = error or f"Каталог кэша недоступен: {cache_dir}"
        refreshing = False
    elif stale and not refreshing and rclone_available:
        if spawn_quota_refresh(remote, cache_dir, ttl):
            refreshing = True

    if not rclone_available and not result["available"]:
        error = "rclone не найден в PATH"
    result["refreshing"] = bool(refreshing)
    result["error"] = error
    return result


def find_desktop_file(name: str) -> Path | None:
    data_home = Path(
        os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local" / "share")
    ).expanduser()
    dirs = [
        data_home / "applications",
        Path("/usr/local/share/applications"),
        Path("/usr/share/applications"),
    ]
    for directory in dirs:
        candidate = directory / f"{name}.desktop"
        if candidate.is_file():
            return candidate
    return None


def rcloneview_launch_command() -> list[str] | None:
    desktop = find_desktop_file("rclone_view")
    if desktop is None:
        return None
    gtk_launch = shutil.which("gtk-launch")
    if gtk_launch:
        return [gtk_launch, desktop.stem]
    for client in ("kioclient6", "kioclient"):
        path = shutil.which(client)
        if path:
            return [path, "exec", str(desktop)]
    return None


def detect_features(remote: str, folder: str) -> dict[str, Any]:
    return {
        "folderExists": bool(folder and os.path.isdir(folder)),
        "rclone": bool(shutil.which("rclone")),
        "rcloneView": bool(rcloneview_launch_command()),
        "logs": bool(shutil.which("konsole")),
        "xdgOpen": bool(shutil.which("xdg-open")),
        "quota": bool(remote and shutil.which("rclone")),
    }


# ---------------------------------------------------------------------------
# Commands


def status_payload(service: str, timer: str, props: dict[str, str], now: int) -> dict[str, Any]:
    current: dict[str, Any] | None = None
    last: dict[str, Any] | None = None
    records, journal_error = read_journal(service)
    props_with_id = dict(props)
    props_with_id["Id"] = props_with_id.get("Id") or service
    service_obj, current, last = build_run_state(props_with_id, records, now)
    return {
        "service": service_obj,
        "current": current,
        "last": last,
        "journalError": journal_error,
    }


def cmd_status(args: argparse.Namespace) -> dict[str, Any]:
    now = now_ms()
    service = normalize_unit(args.service, ".service")
    timer = normalize_unit(args.timer, ".timer")
    ttl = clamp_ttl(args.quota_ttl)
    cache_dir = resolve_cache_dir(args.cache_dir)

    svc_props, svc_error = systemctl_show(service, SERVICE_PROPS)
    if svc_props is None:
        return {
            "ok": False,
            "now": now,
            "error": f"Не удалось получить состояние systemd: {short_error(svc_error)}",
        }

    load_state = svc_props.get("LoadState", "") or "not-found"
    timer_props, _timer_error = systemctl_show(timer, TIMER_PROPS)
    schedule = get_timer_schedule(timer) if (timer_props or {}).get("LoadState") == "loaded" else {}
    timer_obj = build_timer(timer, timer_props, schedule)

    remote, folder, exec_start = resolve_paths(args, svc_props.get("ExecStart", ""))
    rclone_available = bool(shutil.which("rclone"))
    quota = load_quota(remote, ttl, cache_dir, rclone_available)
    folder_display = folder
    home = str(Path.home())
    if folder == home:
        folder_display = "~"
    elif folder.startswith(home + os.sep):
        folder_display = "~" + folder[len(home) :]

    payload: dict[str, Any] = {
        "ok": True,
        "now": now,
        "service": {
            "name": svc_props.get("Id") or service,
            "loadState": load_state,
            "activeState": svc_props.get("ActiveState", "") or "inactive",
            "subState": svc_props.get("SubState", "") or "dead",
            "result": svc_props.get("Result", "") or "",
            "exitCode": None,
            "running": False,
            "failed": False,
            "startedAt": None,
            "finishedAt": None,
            "invocationId": "",
        },
        "timer": timer_obj,
        "paths": {"remote": remote, "folder": folder, "folderDisplay": folder_display},
        "current": None,
        "last": None,
        "quota": quota,
        "features": detect_features(remote, folder),
        "problem": "",
    }

    if load_state != "loaded":
        payload["problem"] = f"Служба {service} не найдена в systemd"
        payload["service"]["loadState"] = load_state
        payload["service"]["failed"] = True
        return payload

    svc_data = status_payload(service, timer, svc_props, now)
    payload.update(svc_data)
    return payload


def action_ok(extra: dict[str, Any] | None = None) -> dict[str, Any]:
    result: dict[str, Any] = {"ok": True}
    if extra:
        result.update(extra)
    return result


def action_error(message: str) -> dict[str, Any]:
    return {"ok": False, "error": short_error(message, limit=500)}


def cmd_action(args: argparse.Namespace) -> dict[str, Any]:
    name = args.name
    service = normalize_unit(args.service, ".service")
    timer = normalize_unit(args.timer, ".timer")
    cache_dir = resolve_cache_dir(args.cache_dir)
    ttl = clamp_ttl(args.quota_ttl)

    if name == "sync":
        rc, out, err, run_err = run_command(
            ["systemctl", "--user", "start", "--no-block", service], timeout=6.0
        )
        if run_err or rc != 0:
            detail = run_err or short_error(err or out) or f"код {rc}"
            return action_error(f"Не удалось запустить синхронизацию: {detail}")
        return action_ok()

    if name == "pause":
        rc, out, err, run_err = run_command(
            ["systemctl", "--user", "stop", timer], timeout=6.0
        )
        if run_err or rc != 0:
            detail = run_err or short_error(err or out) or f"код {rc}"
            return action_error(f"Не удалось приостановить таймер: {detail}")
        return action_ok()

    if name == "resume":
        rc, out, err, run_err = run_command(
            ["systemctl", "--user", "start", timer], timeout=6.0
        )
        if run_err or rc != 0:
            detail = run_err or short_error(err or out) or f"код {rc}"
            return action_error(f"Не удалось возобновить таймер: {detail}")
        return action_ok()

    if name == "refresh":
        remote, _folder, _exec_start = resolve_paths(args)
        remote = normalize_remote(remote)
        if not remote:
            return action_error("Не удалось определить remote rclone")
        if not shutil.which("rclone"):
            return action_error("rclone не найден в PATH")
        if not spawn_quota_refresh(remote, cache_dir, ttl):
            return action_error("Не удалось запустить обновление квоты")
        return action_ok()

    if name == "open-folder":
        _remote, folder, _exec_start = resolve_paths(args)
        if not folder:
            return action_error("Локальная папка не определена")
        if not os.path.isdir(folder):
            return action_error(f"Папка не найдена: {folder}")
        opener = shutil.which("xdg-open")
        if not opener:
            return action_error("xdg-open не найден в PATH")
        ok, detail = spawn_detached([opener, folder])
        if not ok:
            return action_error(f"Не удалось открыть папку: {detail}")
        return action_ok()

    if name == "open-app":
        cmd = rcloneview_launch_command()
        if not cmd:
            return action_error("RcloneView (rclone_view.desktop) не найден")
        ok, detail = spawn_detached(cmd)
        if not ok:
            return action_error(f"Не удалось запустить RcloneView: {detail}")
        return action_ok()

    if name == "logs":
        konsole = shutil.which("konsole")
        if not konsole:
            return action_error("Konsole не найден в PATH")
        ok, detail = spawn_detached(
            [
                konsole,
                "-e",
                "journalctl",
                "--user",
                "-u",
                service,
                "-f",
                "-n",
                "100",
            ]
        )
        if not ok:
            return action_error(f"Не удалось открыть журнал: {detail}")
        return action_ok()

    return action_error(f"Неизвестное действие: {name}")


def cmd_quota_refresh(args: argparse.Namespace) -> None:
    remote = normalize_remote(args.remote)
    if not remote:
        return
    refresh_quota_cache(remote, resolve_cache_dir(args.cache_dir))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Rclone Google Drive widget helper")
    parser.add_argument("--service", default="", help="systemd user service unit")
    parser.add_argument("--timer", default="", help="systemd user timer unit")
    parser.add_argument("--remote", default="", help="rclone remote name")
    parser.add_argument("--folder", default="", help="local sync folder")
    parser.add_argument(
        "--quota-ttl",
        type=int,
        default=DEFAULT_QUOTA_TTL,
        help="quota cache lifetime in seconds",
    )
    parser.add_argument("--cache-dir", default="", help="quota cache directory")
    parser.add_argument(
        "--nonce", default="", help=argparse.SUPPRESS
    )  # makes each poll command unique so the data engine re-runs it immediately
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("status", help="print widget state as JSON")
    action_parser = subparsers.add_parser("action", help="execute an action")
    action_parser.add_argument("name", choices=ACTION_NAMES)
    subparsers.add_parser("quota-refresh", help="refresh the quota cache (internal)")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "status":
            result: dict[str, Any] | None = cmd_status(args)
        elif args.command == "action":
            result = cmd_action(args)
        elif args.command == "quota-refresh":
            cmd_quota_refresh(args)
            result = None
        else:
            result = {"ok": False, "error": f"Неизвестная команда: {args.command}"}
    except Exception as exc:  # keep the widget alive even if something unexpected happens
        result = {"ok": False, "error": f"Внутренняя ошибка помощника: {exc}"}
    if result is not None:
        print(json.dumps(result, ensure_ascii=False, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
