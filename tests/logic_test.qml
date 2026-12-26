import QtQuick
import "../package/org.bestuzheff.rclonedrive/contents/ui/logic.js" as Logic

Item {
    property int failures: 0
    function check(name, condition, actual) {
        if (!condition) {
            failures += 1;
            console.log("FAIL: " + name + " => " + JSON.stringify(actual));
        } else {
            console.log("ok:   " + name);
        }
    }
    function baseRaw(now) {
        return {
            ok: true,
            now: now,
            service: {name: "rclone-bisync.service", loadState: "loaded", activeState: "inactive", subState: "dead", result: "success", exitCode: 0, running: false, failed: false, startedAt: now - 60000, finishedAt: now - 55800},
            timer: {name: "rclone-bisync.timer", loadState: "loaded", available: true, active: true, enabled: true, state: "waiting", nextRunAt: now + 240000, lastRunAt: now - 60000},
            paths: {remote: "gdrive", folder: "/home/bestuzheff/GoogleDrive", folderDisplay: "~/GoogleDrive"},
            last: {status: "success", summary: "Bisync successful", error: "", startedAt: now - 60000, finishedAt: now - 55800, durationMs: 4200, stats: {bytesDone: 0, bytesTotal: 0, checksTotal: 888, transferredAny: false, progressPercent: 100}},
            current: null,
            quota: {available: true, refreshing: false, error: "", total: 107374182400, used: 47993695066, trashed: 44620478338, other: 32240746917, free: 27139740417, updatedAt: now - 120000, checkedAt: now - 120000, canRefresh: true, remote: "gdrive"},
            features: {folderExists: true, rcloneView: true, logs: true, quota: true},
            problem: ""
        };
    }
    Component.onCompleted: {
        const now = Date.now();
        let raw = baseRaw(now);
        let m = Logic.derive(raw, true, "", now);
        check("synced.kind", m.kind === "synced", m.kind);
        check("synced.heading", m.statusHeading === "Последняя синхронизация", m.statusHeading);
        check("synced.next", m.nextText === "через\u00a04\u00a0мин", m.nextText);
        check("synced.lastLine no prefix", m.lastLine.indexOf("Последняя:") === -1 && m.lastLine.indexOf("4,2\u00a0с") !== -1, m.lastLine);
        check("synced.lastDetail", m.lastDetail === "Изменений нет · проверено 888", m.lastDetail);
        check("synced.quotaLine", m.quotaLine === "74,7\u00a0ГиБ из 100\u00a0ГиБ", m.quotaLine);
        check("synced.quotaDetail", m.quotaDetail === "Свободно 25,3\u00a0ГиБ · корзина 41,6\u00a0ГиБ", m.quotaDetail);
        check("synced.quotaFraction", Math.abs(m.quotaFraction - 0.74717) < 0.001, m.quotaFraction);
        check("synced.tooltip", m.tooltip.indexOf("Синхронизировано") === 0 && m.tooltip.indexOf("Следующая: через\u00a04\u00a0мин") !== -1, m.tooltip);
        check("synced.canSync", m.canSync === true && m.syncButtonText === "Синхронизировать", m.syncButtonText);

        // Transfer in progress
        raw = baseRaw(now);
        raw.service.running = true;
        raw.service.activeState = "activating";
        raw.service.result = "";
        raw.service.exitCode = null;
        raw.timer.active = false;
        raw.last = null;
        raw.current = {startedAt: now - 125000, durationMs: 125000, stats: {bytesDone: 2.5 * 1024 * 1024, bytesTotal: 10 * 1024 * 1024, bytesPercent: 25, speedBytes: 1.5 * 1024 * 1024, etaSeconds: 5, filesDone: 2, filesTotal: 8, filesPercent: 25, checksDone: 10, checksTotal: 100, checksPercent: 10, progressPercent: 25, transferredAny: true}};
        m = Logic.derive(raw, true, "", now);
        check("progress.kind", m.kind === "syncing", m.kind);
        check("progress.status", m.statusLabel === "Синхронизация" && m.statusHeading === "Идёт синхронизация", m.statusLabel + "/" + m.statusHeading);
        check("progress.elapsed", m.nextText === "2:05", m.nextText);
        check("progress.fraction", m.progressFraction === 0.25 && m.progressIndeterminate === false, m.progressFraction + "/" + m.progressIndeterminate);
        check("progress.line1", m.progressLine === "2,50\u00a0МиБ из 10,0\u00a0МиБ (25%) · 1,50\u00a0МиБ/с", m.progressLine);
        check("progress.line2", m.progressLine2 === "Файлы: 2 из 8 · осталось 5\u00a0с", m.progressLine2);
        check("progress.button disabled", m.canSync === false && m.syncButtonText === "Синхронизация…", m.syncButtonText);

        // Running, no stats yet
        raw.current = {startedAt: now - 3000, durationMs: 3000, stats: null};
        m = Logic.derive(raw, true, "", now);
        check("nostats.indeterminate", m.progressIndeterminate === true && m.progressFraction === 0, m.progressIndeterminate);
        check("nostats.line1", m.progressLine === "rclone готовит список файлов…", m.progressLine);

        // Checks phase
        raw.current = {startedAt: now - 8000, durationMs: 8000, stats: {bytesDone: 0, bytesTotal: 0, bytesPercent: null, speedBytes: 0, etaSeconds: null, checksDone: 50, checksTotal: 200, checksPercent: 25, listed: 250, progressPercent: 25, transferredAny: false}};
        m = Logic.derive(raw, true, "", now);
        check("checks.line1", m.progressLine === "Проверка файлов: 50 из 200 (25%)", m.progressLine);
        check("checks.line2", m.progressLine2 === "Найдено файлов: 250", m.progressLine2);

        // Failed run
        raw = baseRaw(now);
        raw.service.activeState = "failed";
        raw.service.subState = "failed";
        raw.service.failed = true;
        raw.service.result = "exit-code";
        raw.service.exitCode = 1;
        raw.last = {status: "failed", summary: "Bisync critical error: cannot find prior Path1 or Path2 listings", error: "Bisync critical error: cannot find prior Path1 or Path2 listings", startedAt: now - 5000, finishedAt: now - 1000, durationMs: 4000, stats: null};
        m = Logic.derive(raw, true, "", now);
        check("error.kind", m.kind === "error" && m.error === true, m.kind);
        check("error.status", m.statusLabel === "Ошибка" && m.statusHeading === "Ошибка синхронизации", m.statusLabel + "/" + m.statusHeading);
        check("error.lastLine", m.lastLine.indexOf("Последняя попытка:") === 0, m.lastLine);
        check("error.detail", m.lastDetail === "Bisync critical error: cannot find prior Path1 or Path2 listings", m.lastDetail);
        check("error.button", m.syncButtonText === "Повторить" && m.canSync === true, m.syncButtonText);
        check("error.tooltip", m.tooltip.indexOf("Ошибка синхронизации") === 0, m.tooltip);

        // Failed without logs
        raw.last = {status: "failed", error: "", startedAt: now - 5000, finishedAt: now - 1000, durationMs: 4000, stats: null};
        m = Logic.derive(raw, true, "", now);
        check("error.fallback exit code", m.lastDetail === "Служба завершилась с кодом 1.", m.lastDetail);

        // Paused + previous success
        raw = baseRaw(now);
        raw.timer.active = false;
        raw.timer.nextRunAt = null;
        m = Logic.derive(raw, true, "", now);
        check("paused.kind", m.kind === "paused" && m.paused === true, m.kind);
        check("paused.status", m.statusLabel === "Пауза" && m.statusHeading === "Автосинхронизация на паузе", m.statusLabel + "/" + m.statusHeading);
        check("paused.nextText", m.nextText === "", m.nextText);
        check("paused.timer", m.timerIcon === "media-playback-start" && m.timerTooltip === "Возобновить автосинхронизацию", m.timerIcon + "/" + m.timerTooltip);
        check("paused.lastLine", m.lastLine.indexOf("Последняя:") === 0, m.lastLine);
        check("paused.tooltip", m.tooltip.indexOf("Автосинхронизация на паузе") === 0, m.tooltip);

        // Timer missing, manual runs only
        raw = baseRaw(now);
        raw.timer = {name: "rclone-bisync.timer", loadState: "not-found", available: false, active: false, nextRunAt: null};
        m = Logic.derive(raw, true, "", now);
        check("notimer.kind", m.kind === "synced" && m.timerAvailable === false, m.kind);
        check("notimer.nextText", m.nextText === "", m.nextText);

        // Service missing
        raw = baseRaw(now);
        raw.service = {name: "missing.service", loadState: "not-found", running: false, failed: true};
        raw.timer.available = false; raw.timer.active = false;
        raw.problem = "Служба missing.service не найдена в systemd";
        raw.last = null; raw.current = null;
        m = Logic.derive(raw, true, "", now);
        check("missing.kind", m.kind === "error" && m.serviceMissing === true, m.kind);
        check("missing.heading", m.statusHeading === "Служба не найдена", m.statusHeading);
        check("missing.detail", m.lastDetail === "Служба missing.service не найдена в systemd", m.lastDetail);
        check("missing.canSync", m.canSync === false, m.canSync);
        check("missing.quota", m.quotaAvailable === true, m.quotaAvailable);

        // Helper errors
        m = Logic.derive({}, false, "python3: command not found", now);
        check("helper.error", m.kind === "error" && m.statusHeading === "Нет связи с помощником" && m.lastDetail === "python3: command not found", m.statusHeading + "/" + m.lastDetail);
        m = Logic.derive({ok: false, error: "systemctl недоступен"}, true, "", now);
        check("helper.okfalse", m.kind === "error" && m.lastDetail === "systemctl недоступен", m.lastDetail);
        m = Logic.derive({}, false, "", now);
        check("loading", m.kind === "idle" && m.statusHeading === "Загрузка…", m.statusHeading);

        // Quota refreshing and quota error
        raw = baseRaw(now);
        raw.quota = {available: false, refreshing: true, error: "", canRefresh: true, remote: "gdrive"};
        m = Logic.derive(raw, true, "", now);
        check("quota.refreshing line", m.quotaLine === "Обновляется…" && m.quotaBarVisible === true && m.quotaIndeterminate === true && m.quotaError === "", m.quotaLine);
        raw.quota = {available: false, refreshing: false, error: "rclone about: network is down", canRefresh: true, remote: "gdrive"};
        m = Logic.derive(raw, true, "", now);
        check("quota.error", m.quotaLine === "Нет данных" && m.quotaError === "rclone about: network is down" && m.quotaBarVisible === false, m.quotaLine + "/" + m.quotaError);
        raw.quota = {available: false, refreshing: false, error: "Remote rclone не определён", canRefresh: false, remote: ""};
        m = Logic.derive(raw, true, "", now);
        check("quota.noremote", m.quotaLine === "Недоступно" && m.quotaError === "Remote rclone не определён", m.quotaLine);

        // Formatting helpers
        check("format.bytes", Logic.formatBytes(0) === "0\u00a0Б" && Logic.formatBytes(1024) === "1,00\u00a0КиБ" && Logic.formatBytes(107374182400) === "100\u00a0ГиБ", Logic.formatBytes(1024));
        check("format.duration", Logic.formatDuration(3800) === "3,8\u00a0с" && Logic.formatDuration(65000) === "1\u00a0мин\u00a05\u00a0с" && Logic.formatDuration(3661000) === "1\u00a0ч\u00a01\u00a0мин", Logic.formatDuration(65000));
        check("format.elapsed", Logic.formatElapsed(125000) === "2:05" && Logic.formatElapsed(3723000) === "1:02:03", Logic.formatElapsed(3723000));
        check("format.plural", Logic.fileCount(1) === "1\u00a0файл" && Logic.fileCount(2) === "2\u00a0файла" && Logic.fileCount(5) === "5\u00a0файлов" && Logic.fileCount(11) === "11\u00a0файлов" && Logic.fileCount(21) === "21\u00a0файл", Logic.fileCount(21));
        check("format.future", Logic.formatRelativeFuture(now + 1500, now) === "через\u00a02\u00a0с" && Logic.formatRelativeFuture(now + 240000, now) === "через\u00a04\u00a0мин", Logic.formatRelativeFuture(now + 1500, now));

        console.log(failures === 0 ? "ALL LOGIC TESTS PASSED" : ("FAILURES: " + failures));
        Qt.exit(failures === 0 ? 0 : 1);
    }
}
