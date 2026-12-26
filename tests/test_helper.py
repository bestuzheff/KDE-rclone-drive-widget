#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Unit tests for rclone-drive-helper.py (stdlib unittest only)."""

from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

HELPER_PATH = (
    Path(__file__).resolve().parent.parent
    / "package"
    / "org.bestuzheff.rclonedrive"
    / "contents"
    / "tools"
    / "rclone-drive-helper.py"
)

spec = importlib.util.spec_from_file_location("rclone_drive_helper", HELPER_PATH)
helper = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(helper)


ANSI = "\x1b"


def journal_record(message, invocation="inv-1", timestamp_us=1_798_300_000_000_000, pid=100):
    return {
        "MESSAGE": message,
        "__REALTIME_TIMESTAMP": str(timestamp_us),
        "_SYSTEMD_INVOCATION_ID": invocation,
        "_PID": str(pid),
    }


FULL_STATS = """INFO  : \nTransferred:   \t   12.500 MiB / 50.000 MiB, 25%, 2.500 MiB/s, ETA 15s
Checks:               100 / 400, 25%, Listed 500
Deleted:                5 (files), 4 (dirs), 10.639 MiB (freed)
Transferred:            3 / 12, 25%
Elapsed time:         12.5s
Errors:                 0
"""

NO_CHANGES_STATS = """INFO  : \nTransferred:   \t          0 B / 0 B, -, 0 B/s, ETA -
Checks:               888 / 888, 100%, Listed 890
Elapsed time:         3.8s
"""


class ExecStartParsingTests(unittest.TestCase):
    EXEC_START = (
        "{ path=/usr/bin/rclone ; argv[]=/usr/bin/rclone bisync /home/bestuzheff/GoogleDrive "
        "gdrive: --filters-file /home/bestuzheff/.config/rclone/bisync-filters.txt "
        "--drive-skip-gdocs --drive-acknowledge-abuse --create-empty-src-dirs "
        "--compare size,modtime,checksum --slow-hash-sync-only --resilient --recover "
        "--max-lock 2m --conflict-resolve newer --log-level INFO ; ignore_errors=no ; "
        "start_time=[Sat 2026-12-26 19:19:47 MSK] ; stop_time=[Sat 2026-12-26 19:19:51 MSK] ; "
        "pid=4018 ; code=exited ; status=0 }"
    )

    def test_detects_local_folder_and_remote(self):
        remote, folder = helper.detect_paths(self.EXEC_START)
        self.assertEqual(remote, "gdrive")
        self.assertEqual(folder, "/home/bestuzheff/GoogleDrive")

    def test_remote_first_and_remote_subpath(self):
        exec_start = "{ path=/usr/bin/rclone ; argv[]=/usr/bin/rclone bisync gdrive:Backup /srv/Backup --verbose ; ignore_errors=no }"
        remote, folder = helper.detect_paths(exec_start)
        self.assertEqual(remote, "gdrive")
        self.assertEqual(folder, "/srv/Backup")

    def test_empty_or_unrelated_exec_start(self):
        self.assertEqual(helper.detect_paths(""), ("", ""))
        self.assertEqual(helper.detect_paths("not a systemd property"), ("", ""))

    def test_normalize_remote(self):
        self.assertEqual(helper.normalize_remote("gdrive:"), "gdrive")
        self.assertEqual(helper.normalize_remote("gdrive:Backup"), "gdrive")
        self.assertEqual(helper.normalize_remote("  "), "")


class StatsParsingTests(unittest.TestCase):
    def test_full_block(self):
        stats = helper.finalize_stats(helper.parse_stats_block(FULL_STATS))
        self.assertIsNotNone(stats)
        self.assertAlmostEqual(stats["bytesDone"], 12.5 * 1024**2)
        self.assertAlmostEqual(stats["bytesTotal"], 50 * 1024**2)
        self.assertEqual(stats["bytesPercent"], 25)
        self.assertAlmostEqual(stats["speedBytes"], 2.5 * 1024**2)
        self.assertAlmostEqual(stats["etaSeconds"], 15.0)
        self.assertEqual(stats["filesDone"], 3)
        self.assertEqual(stats["filesTotal"], 12)
        self.assertEqual(stats["filesPercent"], 25)
        self.assertEqual(stats["checksDone"], 100)
        self.assertEqual(stats["checksTotal"], 400)
        self.assertEqual(stats["listed"], 500)
        self.assertEqual(stats["deletedFiles"], 5)
        self.assertEqual(stats["deletedDirs"], 4)
        self.assertAlmostEqual(stats["freedBytes"], 10.639 * 1024**2, places=1)
        self.assertAlmostEqual(stats["elapsedSeconds"], 12.5)
        self.assertEqual(stats["errors"], 0)
        self.assertAlmostEqual(stats["progressPercent"], 25.0)
        self.assertTrue(stats["transferredAny"])

    def test_no_changes_block(self):
        raw = helper.parse_stats_block(NO_CHANGES_STATS.lstrip())
        self.assertIsNone(raw["bytesPercent"])
        self.assertEqual(raw["bytesDone"], 0.0)
        self.assertEqual(raw["checksDone"], 888)
        stats = helper.finalize_stats(raw)
        self.assertFalse(stats["transferredAny"])
        self.assertEqual(stats["progressPercent"], 100.0)

    def test_progress_falls_back_to_checks_while_listing(self):
        text = (
            "Transferred: \t 0 B / 0 B, -, 0 B/s, ETA -\n"
            "Checks: 50 / 200, 25%, Listed 250\n"
            "Elapsed time: 2.0s\n"
        )
        stats = helper.finalize_stats(helper.parse_stats_block(text))
        self.assertAlmostEqual(stats["progressPercent"], 25.0)
        self.assertEqual(stats["listed"], 250)

    def test_parse_go_duration(self):
        self.assertEqual(helper.parse_go_duration("1m2.5s"), 62.5)
        self.assertEqual(helper.parse_go_duration("2h3m4s"), 7384.0)
        self.assertEqual(helper.parse_go_duration("0s"), 0.0)
        self.assertIsNone(helper.parse_go_duration("-"))
        self.assertIsNone(helper.parse_go_duration("garbage"))

    def test_finalize_without_data(self):
        self.assertIsNone(helper.finalize_stats(None))
        self.assertIsNone(helper.finalize_stats({}))


class RunInfoExtractionTests(unittest.TestCase):
    def test_success_log_with_ansi_and_stats(self):
        records = [
            journal_record("INFO  : Building Path1 and Path2 listings", timestamp_us=1_000_000),
            journal_record(
                f"INFO  : {ANSI}[32mBisync successful{ANSI}[0m\n",
                timestamp_us=2_000_000,
            ),
            journal_record(NO_CHANGES_STATS, timestamp_us=3_000_000),
        ]
        info = helper.extract_run_info(records, "inv-1")
        self.assertTrue(info["success"])
        self.assertEqual(info["error"], "")
        self.assertEqual(info["recordCount"], 3)
        self.assertAlmostEqual(info["stats"]["elapsedSeconds"], 3.8)
        self.assertEqual(info["firstAt"], 1000)
        self.assertEqual(info["lastAt"], 3000)

    def test_failure_log_uses_error_and_ignores_other_invocations(self):
        records = [
            journal_record("INFO  : Bisync successful", invocation="old", timestamp_us=1),
            journal_record("INFO  : Building Path1 and Path2 listings", invocation="inv-2", timestamp_us=2),
            journal_record(
                f"ERROR : {ANSI}[31mBisync critical error: cannot find prior Path1 or Path2 listings{ANSI}[0m",
                invocation="inv-2",
                timestamp_us=3,
            ),
            journal_record("NOTICE: Bisync aborted. Must run --resync to recover.", invocation="inv-2", timestamp_us=4),
        ]
        info = helper.extract_run_info(records, "inv-2")
        self.assertFalse(info["success"])
        self.assertIn("Bisync critical error", info["error"])
        self.assertNotIn("\x1b", info["error"])
        self.assertEqual(info["recordCount"], 3)

    def test_notice_is_fallback_error(self):
        records = [
            journal_record("NOTICE: Bisync lock file already exists", timestamp_us=1),
        ]
        info = helper.extract_run_info(records, "inv-1")
        self.assertFalse(info["success"])
        self.assertEqual(info["error"], "Bisync lock file already exists")

    def test_crlf_and_wrapped_message(self):
        records = [
            journal_record("INFO  : Bisync successful\r\n", timestamp_us=1),
            journal_record(list(NO_CHANGES_STATS.encode()), timestamp_us=2),
        ]
        info = helper.extract_run_info(records, "inv-1")
        self.assertTrue(info["success"])
        self.assertEqual(info["stats"]["checksTotal"], 888)


class RunStateTests(unittest.TestCase):
    def props(self, **overrides):
        base = {
            "Id": "rclone-bisync.service",
            "LoadState": "loaded",
            "ActiveState": "inactive",
            "SubState": "dead",
            "Result": "success",
            "ExecMainStatus": "0",
            "ExecMainStartTimestamp": "@1798300000",
            "ExecMainExitTimestamp": "@1798300004",
            "ActiveEnterTimestamp": "",
            "InactiveEnterTimestamp": "@1798300004",
            "InvocationID": "inv-1",
            "ExecStart": ExecStartParsingTests.EXEC_START,
        }
        base.update(overrides)
        return base

    def test_successful_finished_run(self):
        records = [
            journal_record("INFO  : Bisync successful", timestamp_us=1_798_300_000_000_000),
            journal_record(NO_CHANGES_STATS, timestamp_us=1_798_300_003_800_000),
        ]
        service, current, last = helper.build_run_state(self.props(), records, now=1_798_300_010_000)
        self.assertFalse(service["running"])
        self.assertFalse(service["failed"])
        self.assertIsNone(current)
        self.assertEqual(last["status"], "success")
        self.assertEqual(last["summary"], "Bisync successful")
        self.assertEqual(last["durationMs"], 3800)
        self.assertEqual(last["stats"]["checksTotal"], 888)

    def test_failed_run_without_logs(self):
        service, current, last = helper.build_run_state(
            self.props(
                ActiveState="failed",
                SubState="failed",
                Result="exit-code",
                ExecMainStatus="1",
                InvocationID="inv-failed",
            ),
            [],
            now=1_798_300_010_000,
        )
        self.assertTrue(service["failed"])
        self.assertEqual(service["exitCode"], 1)
        self.assertIsNone(current)
        self.assertEqual(last["status"], "failed")
        self.assertEqual(last["error"], "")
        self.assertEqual(last["durationMs"], 4000)

    def test_failed_run_with_error_log(self):
        records = [
            journal_record("ERROR : directory not found", invocation="inv-failed", timestamp_us=2_000_000),
        ]
        _service, _current, last = helper.build_run_state(
            self.props(
                ActiveState="failed",
                SubState="failed",
                Result="exit-code",
                ExecMainStatus="1",
                InvocationID="inv-failed",
            ),
            records,
            now=1,
        )
        self.assertEqual(last["status"], "failed")
        self.assertEqual(last["error"], "directory not found")

    def test_running_state_with_previous_stats_from_current_invocation(self):
        records = [
            journal_record(FULL_STATS, invocation="inv-run", timestamp_us=2_000_000),
        ]
        service, current, last = helper.build_run_state(
            self.props(
                ActiveState="activating",
                SubState="start",
                Result="",
                ExecMainStatus="",
                InvocationID="inv-run",
                ExecMainStartTimestamp="@1798300010",
                ExecMainExitTimestamp="",
                InactiveEnterTimestamp="",
            ),
            records,
            now=1_798_300_020_000,
        )
        self.assertTrue(service["running"])
        self.assertFalse(service["failed"])
        self.assertIsNotNone(current)
        self.assertIsNone(last)
        self.assertEqual(current["startedAt"], 1_798_300_010_000)
        self.assertEqual(current["durationMs"], 10_000)
        self.assertEqual(current["stats"]["filesDone"], 3)
        self.assertEqual(current["stats"]["checksTotal"], 400)

    def test_never_run_unit_has_no_last(self):
        service, current, last = helper.build_run_state(
            self.props(
                Result="success",
                ExecMainStatus="",
                InvocationID="",
                ExecMainStartTimestamp="",
                ExecMainExitTimestamp="",
                InactiveEnterTimestamp="",
            ),
            [],
            now=1,
        )
        self.assertFalse(service["failed"])
        self.assertIsNone(current)
        self.assertIsNone(last)


class TimerTests(unittest.TestCase):
    def test_active_timer_prefers_list_timers_json(self):
        timer = helper.build_timer(
            "rclone-bisync.timer",
            {
                "Id": "rclone-bisync.timer",
                "LoadState": "loaded",
                "ActiveState": "active",
                "SubState": "waiting",
                "UnitFileState": "enabled",
                "LastTriggerUSec": "@1798300000",
                "NextElapseUSecRealtime": "",
            },
            {"next": 1_798_300_060_123_456, "last": 1_798_300_000_123_456, "unit": "rclone-bisync.timer"},
        )
        self.assertTrue(timer["available"])
        self.assertTrue(timer["active"])
        self.assertTrue(timer["enabled"])
        self.assertEqual(timer["nextRunAt"], 1_798_300_060_123)
        self.assertEqual(timer["lastRunAt"], 1_798_300_000_123)

    def test_stopped_timer_has_no_next_run(self):
        timer = helper.build_timer(
            "rclone-bisync.timer",
            {
                "Id": "rclone-bisync.timer",
                "LoadState": "loaded",
                "ActiveState": "inactive",
                "SubState": "dead",
                "UnitFileState": "enabled",
                "LastTriggerUSec": "@1798300000",
                "NextElapseUSecRealtime": "",
            },
            {"next": None, "last": 1_798_300_000_000_000, "unit": "rclone-bisync.timer"},
        )
        self.assertTrue(timer["available"])
        self.assertFalse(timer["active"])
        self.assertIsNone(timer["nextRunAt"])
        self.assertEqual(timer["lastRunAt"], 1_798_300_000_000)

    def test_missing_timer(self):
        timer = helper.build_timer("missing.timer", {"LoadState": "not-found"}, {})
        self.assertFalse(timer["available"])
        self.assertFalse(timer["active"])
        self.assertIsNone(timer["nextRunAt"])


class QuotaCacheTests(unittest.TestCase):
    def test_refresh_cache_success_and_failure_keep_last_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache_dir = Path(tmp)
            original_fetch = helper.fetch_quota
            try:
                helper.fetch_quota = lambda remote, timeout=25.0: (
                    {"total": 1000, "used": 400, "trashed": 100, "other": 50, "free": 550},
                    "",
                )
                helper.refresh_quota_cache("gdrive", cache_dir)
                cache_path, _lock_path = helper.quota_cache_paths(cache_dir, "gdrive")
                payload = json.loads(cache_path.read_text(encoding="utf-8"))
                self.assertEqual(payload["data"]["total"], 1000)
                self.assertEqual(payload["error"], "")
                self.assertGreater(payload["updatedAt"], 0)

                helper.fetch_quota = lambda remote, timeout=25.0: (None, "network is down")
                helper.refresh_quota_cache("gdrive", cache_dir)
                payload = json.loads(cache_path.read_text(encoding="utf-8"))
                self.assertEqual(payload["data"]["total"], 1000)
                self.assertEqual(payload["error"], "network is down")
                self.assertGreater(payload["updatedAt"], 0)
                self.assertGreaterEqual(payload["checkedAt"], payload["updatedAt"])
            finally:
                helper.fetch_quota = original_fetch

    def test_load_quota_without_remote(self):
        with tempfile.TemporaryDirectory() as tmp:
            quota = helper.load_quota("", 300, Path(tmp), True)
            self.assertFalse(quota["available"])
            self.assertFalse(quota["canRefresh"])
            self.assertIn("Remote", quota["error"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
