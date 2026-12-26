.pragma library

// Pure presentation logic for the Rclone Google Drive widget.

function toNumber(value, fallback) {
    if (value === null || value === undefined || value === "") {
        return fallback;
    }
    const number = Number(value);
    return isFinite(number) ? number : fallback;
}

function clamp(value, low, high) {
    return Math.max(low, Math.min(high, value));
}

function pad2(value) {
    return value < 10 ? "0" + value : String(value);
}

function collapse(text) {
    return String(text === null || text === undefined ? "" : text)
        .replace(/\s+/g, " ")
        .trim();
}

function truncate(text, maxLength) {
    const value = collapse(text);
    if (value.length <= maxLength) {
        return value;
    }
    return value.slice(0, Math.max(1, maxLength - 1)).replace(/\s+\S*$/, "") + "…";
}

function formatFixed(value, digits) {
    return Number(value).toFixed(digits).replace(".", ",");
}

function formatBytes(bytes) {
    if (bytes === null || bytes === undefined || bytes === "" || !isFinite(Number(bytes))) {
        return "—";
    }
    let value = Math.max(0, Number(bytes));
    const units = ["Б", "КиБ", "МиБ", "ГиБ", "ТиБ"];
    let index = 0;
    while (value >= 1024 && index < units.length - 1) {
        value /= 1024;
        index += 1;
    }
    let digits = 0;
    if (index > 0) {
        digits = value >= 100 ? 0 : (value >= 10 ? 1 : 2);
    }
    return formatFixed(value, digits) + "\u00a0" + units[index];
}

function formatSpeed(bytesPerSecond) {
    if (bytesPerSecond === null || bytesPerSecond === undefined || !isFinite(Number(bytesPerSecond))) {
        return "—";
    }
    return formatBytes(Math.max(0, Number(bytesPerSecond))) + "/с";
}

function formatDuration(ms) {
    if (ms === null || ms === undefined || !isFinite(Number(ms))) {
        return "";
    }
    const seconds = Math.max(0, Number(ms) / 1000);
    if (seconds < 10) {
        return formatFixed(seconds, 1) + "\u00a0с";
    }
    if (seconds < 60) {
        return Math.round(seconds) + "\u00a0с";
    }
    const totalSeconds = Math.round(seconds);
    const minutes = Math.floor(totalSeconds / 60);
    const restSeconds = totalSeconds % 60;
    if (minutes < 60) {
        return minutes + "\u00a0мин" + (restSeconds > 0 ? "\u00a0" + restSeconds + "\u00a0с" : "");
    }
    const hours = Math.floor(minutes / 60);
    const restMinutes = minutes % 60;
    return hours + "\u00a0ч" + (restMinutes > 0 ? "\u00a0" + restMinutes + "\u00a0мин" : "");
}

function formatElapsed(ms) {
    const totalSeconds = Math.max(0, Math.floor(toNumber(ms, 0) / 1000));
    const hours = Math.floor(totalSeconds / 3600);
    const minutes = Math.floor((totalSeconds % 3600) / 60);
    const seconds = totalSeconds % 60;
    if (hours > 0) {
        return hours + ":" + pad2(minutes) + ":" + pad2(seconds);
    }
    return minutes + ":" + pad2(seconds);
}

function formatEta(seconds) {
    const value = toNumber(seconds, -1);
    if (value < 0) {
        return "";
    }
    const total = Math.max(0, Math.ceil(value));
    if (total <= 0) {
        return "0\u00a0с";
    }
    if (total < 60) {
        return total + "\u00a0с";
    }
    const minutes = Math.ceil(total / 60);
    if (minutes < 60) {
        return minutes + "\u00a0мин";
    }
    const hours = Math.floor(minutes / 60);
    const restMinutes = minutes % 60;
    return hours + "\u00a0ч" + (restMinutes > 0 ? "\u00a0" + restMinutes + "\u00a0мин" : "");
}

function plural(count, one, few, many) {
    const mod100 = Math.abs(Math.round(count)) % 100;
    const mod10 = mod100 % 10;
    if (mod100 > 10 && mod100 < 20) {
        return many;
    }
    if (mod10 === 1) {
        return one;
    }
    if (mod10 >= 2 && mod10 <= 4) {
        return few;
    }
    return many;
}

function fileCount(count) {
    const value = Math.round(toNumber(count, 0));
    return value + "\u00a0" + plural(value, "файл", "файла", "файлов");
}

function dirCount(count) {
    const value = Math.round(toNumber(count, 0));
    return value + "\u00a0" + plural(value, "папка", "папки", "папок");
}

function formatRelativeFuture(timestamp, now) {
    const ts = toNumber(timestamp, 0);
    if (ts <= 0) {
        return "";
    }
    const diff = ts - now;
    if (diff <= 1000) {
        return "вот-вот";
    }
    if (diff < 60000) {
        return "через\u00a0" + Math.max(1, Math.ceil(diff / 1000)) + "\u00a0с";
    }
    const totalMinutes = Math.floor(diff / 60000);
    if (totalMinutes < 60) {
        return "через\u00a0" + totalMinutes + "\u00a0мин";
    }
    const hours = Math.floor(totalMinutes / 60);
    const minutes = totalMinutes % 60;
    return "через\u00a0" + hours + "\u00a0ч" + (minutes > 0 ? "\u00a0" + minutes + "\u00a0мин" : "");
}

function formatRelativePast(timestamp, now) {
    const ts = toNumber(timestamp, 0);
    if (ts <= 0) {
        return "";
    }
    const diff = Math.max(0, now - ts);
    if (diff < 10000) {
        return "только что";
    }
    if (diff < 60000) {
        return Math.floor(diff / 1000) + "\u00a0с назад";
    }
    const minutes = Math.floor(diff / 60000);
    if (minutes < 60) {
        return minutes + "\u00a0мин назад";
    }
    const hours = Math.floor(minutes / 60);
    if (hours < 24) {
        return hours + "\u00a0ч назад";
    }
    const days = Math.floor(hours / 24);
    return days + "\u00a0дн. назад";
}

function formatClock(timestamp) {
    const ts = toNumber(timestamp, 0);
    if (ts <= 0) {
        return "";
    }
    const date = new Date(ts);
    return pad2(date.getHours()) + ":" + pad2(date.getMinutes());
}

function formatLastWhen(timestamp, now) {
    const ts = toNumber(timestamp, 0);
    if (ts <= 0) {
        return "";
    }
    const date = new Date(ts);
    const current = new Date(now);
    const dayStart = function(value) {
        return new Date(value.getFullYear(), value.getMonth(), value.getDate()).getTime();
    };
    const dayDiff = Math.round((dayStart(current) - dayStart(date)) / 86400000);
    const time = formatClock(ts);
    if (dayDiff === 0) {
        return "сегодня, " + time;
    }
    if (dayDiff === 1) {
        return "вчера, " + time;
    }
    if (date.getFullYear() === current.getFullYear()) {
        return pad2(date.getDate()) + "." + pad2(date.getMonth() + 1) + ", " + time;
    }
    return pad2(date.getDate()) + "." + pad2(date.getMonth() + 1) + "." + date.getFullYear() + ", " + time;
}

function formatPercent(value) {
    const number = toNumber(value, NaN);
    if (isNaN(number)) {
        return "";
    }
    return Math.round(clamp(number, 0, 100)) + "%";
}

function defaultModel() {
    return {
        available: false,
        kind: "unavailable",
        statusLabel: "Нет данных",
        statusHeading: "Нет данных",
        nextText: "",
        lastLine: "",
        lastDetail: "",
        error: false,
        running: false,
        paused: false,
        showProgress: false,
        progressFraction: 0,
        progressIndeterminate: false,
        progressLine: "",
        progressLine2: "",
        syncButtonText: "Синхронизировать",
        syncButtonIcon: "folder-sync",
        canSync: false,
        timerAvailable: false,
        timerTooltip: "",
        timerIcon: "media-playback-pause",
        hasFolder: false,
        hasRcloneView: false,
        hasLogs: false,
        locationLine: "",
        remote: "",
        folder: "",
        quotaAvailable: false,
        quotaRefreshing: false,
        quotaLine: "Нет данных",
        quotaDetail: "",
        quotaError: "",
        quotaFraction: 0,
        quotaBarVisible: false,
        quotaIndeterminate: false,
        quotaCanRefresh: false,
        quotaTone: "neutral",
        quotaTooltip: "Обновить квоту",
        tooltip: "Google Drive",
        compactTooltip: "Google Drive",
        serviceName: "",
        timerName: "",
        serviceMissing: false
    };
}

function applyQuota(model, source, now) {
    const quota = (source && source.quota) || {};
    const total = Math.max(0, toNumber(quota.total, 0));
    const used = Math.max(0, toNumber(quota.used, 0));
    const other = Math.max(0, toNumber(quota.other, 0));
    const trashed = Math.max(0, toNumber(quota.trashed, 0));
    const free = Math.max(0, toNumber(quota.free, 0));
    const available = !!quota.available && total > 0;
    const refreshing = !!quota.refreshing;
    const error = collapse(quota.error || "");
    const updatedAt = toNumber(quota.updatedAt, 0);

    model.quotaAvailable = available;
    model.quotaRefreshing = refreshing;
    model.quotaCanRefresh = !!quota.canRefresh;
    model.quotaError = "";

    if (available) {
        const occupied = used + other;
        model.quotaFraction = clamp(occupied / total, 0, 1);
        model.quotaLine = formatBytes(occupied) + " из " + formatBytes(total);
        let detail = "Свободно " + formatBytes(free);
        if (trashed > 0) {
            detail += " · корзина " + formatBytes(trashed);
        }
        model.quotaDetail = detail;
        model.quotaBarVisible = true;
        model.quotaIndeterminate = false;
        if (model.quotaFraction >= 0.9) {
            model.quotaTone = "error";
        } else if (model.quotaFraction >= 0.75) {
            model.quotaTone = "warn";
        } else {
            model.quotaTone = "busy";
        }
    } else if (refreshing) {
        model.quotaLine = "Обновляется…";
        model.quotaDetail = "";
        model.quotaBarVisible = true;
        model.quotaIndeterminate = true;
        model.quotaTone = "neutral";
    } else {
        model.quotaLine = quota.remote ? "Нет данных" : "Недоступно";
        model.quotaDetail = "";
        model.quotaBarVisible = false;
        model.quotaIndeterminate = false;
        model.quotaTone = "neutral";
    }

    if (!refreshing && error.length > 0) {
        model.quotaError = truncate(error, 220);
    }

    if (refreshing) {
        model.quotaTooltip = "Обновление квоты…";
    } else if (available && updatedAt > 0) {
        model.quotaTooltip = "Обновить квоту · обновлено " + formatRelativePast(updatedAt, now);
    } else {
        model.quotaTooltip = "Обновить квоту";
    }
}

function describeLastStats(stats) {
    if (!stats) {
        return "";
    }
    const parts = [];
    const filesDone = Math.max(0, toNumber(stats.filesDone, 0));
    const bytesDone = Math.max(0, toNumber(stats.bytesDone, 0));
    const deletedFiles = Math.max(0, toNumber(stats.deletedFiles, 0));
    const deletedDirs = Math.max(0, toNumber(stats.deletedDirs, 0));
    const freedBytes = Math.max(0, toNumber(stats.freedBytes, 0));

    if (filesDone > 0) {
        let transfer = "Перенесено: " + fileCount(filesDone);
        if (bytesDone > 0) {
            transfer += ", " + formatBytes(bytesDone);
        }
        parts.push(transfer);
    } else if (bytesDone > 0) {
        parts.push("Перенесено: " + formatBytes(bytesDone));
    }

    if (deletedFiles > 0 || deletedDirs > 0) {
        const deleted = [];
        if (deletedFiles > 0) {
            deleted.push(fileCount(deletedFiles));
        }
        if (deletedDirs > 0) {
            deleted.push(dirCount(deletedDirs));
        }
        let deletionText = "Удалено: " + deleted.join(", ");
        if (freedBytes > 0) {
            deletionText += " (" + formatBytes(freedBytes) + ")";
        }
        parts.push(deletionText);
    }

    if (parts.length === 0) {
        parts.push("Изменений нет");
    }
    if (toNumber(stats.checksTotal, 0) > 0) {
        parts.push("проверено " + Math.round(toNumber(stats.checksTotal, 0)));
    }
    return parts.join(" · ");
}

function progressFor(current, now) {
    const info = {
        fraction: 0,
        indeterminate: true,
        line1: "",
        line2: "",
        elapsedMs: 0
    };
    const startedAt = current ? toNumber(current.startedAt, 0) : 0;
    if (startedAt > 0) {
        info.elapsedMs = Math.max(0, now - startedAt);
    } else if (current) {
        info.elapsedMs = Math.max(0, toNumber(current.durationMs, 0));
    }

    const stats = current && current.stats ? current.stats : null;
    if (!stats) {
        info.line1 = "rclone готовит список файлов…";
        info.line2 = "Прогресс появится после первых данных журнала";
        return info;
    }

    const bytesTotal = Math.max(0, toNumber(stats.bytesTotal, 0));
    const bytesDone = Math.max(0, toNumber(stats.bytesDone, 0));
    const filesTotal = Math.max(0, toNumber(stats.filesTotal, 0));
    const filesDone = Math.max(0, toNumber(stats.filesDone, 0));
    const checksTotal = Math.max(0, toNumber(stats.checksTotal, 0));
    const checksDone = Math.max(0, toNumber(stats.checksDone, 0));
    const listed = Math.max(0, toNumber(stats.listed, 0));
    const speed = Math.max(0, toNumber(stats.speedBytes, 0));
    const hasPercent = stats.progressPercent !== null && stats.progressPercent !== undefined && isFinite(Number(stats.progressPercent));
    const percent = hasPercent ? clamp(Number(stats.progressPercent), 0, 100) : null;
    const hasEta = stats.etaSeconds !== null && stats.etaSeconds !== undefined && isFinite(Number(stats.etaSeconds));
    const eta = hasEta ? Math.max(0, Number(stats.etaSeconds)) : null;

    info.indeterminate = percent === null;
    info.fraction = percent === null ? 0 : percent / 100;

    if (bytesTotal > 0) {
        let line1 = formatBytes(bytesDone) + " из " + formatBytes(bytesTotal);
        if (percent !== null) {
            line1 += " (" + Math.round(percent) + "%)";
        }
        if (speed > 0) {
            line1 += " · " + formatSpeed(speed);
        }
        info.line1 = line1;
        const detail = [];
        if (filesTotal > 0) {
            detail.push("Файлы: " + filesDone + " из " + filesTotal);
        } else if (checksTotal > 0) {
            detail.push("Проверено " + checksDone + " из " + checksTotal);
        }
        if (eta !== null && eta > 0) {
            detail.push("осталось " + formatEta(eta));
        }
        info.line2 = detail.join(" · ");
    } else if (filesTotal > 0) {
        let line1 = "Файлы: " + filesDone + " из " + filesTotal;
        if (percent !== null) {
            line1 += " (" + Math.round(percent) + "%)";
        }
        if (speed > 0) {
            line1 += " · " + formatSpeed(speed);
        }
        info.line1 = line1;
        if (eta !== null && eta > 0) {
            info.line2 = "осталось " + formatEta(eta);
        }
    } else if (checksTotal > 0) {
        let line1 = "Проверка файлов: " + checksDone + " из " + checksTotal;
        if (percent !== null) {
            line1 += " (" + Math.round(percent) + "%)";
        }
        info.line1 = line1;
        if (checksDone >= checksTotal) {
            info.line2 = "Сверка списков завершена";
        } else if (listed > 0) {
            info.line2 = "Найдено файлов: " + listed;
        }
    } else {
        info.line1 = "Синхронизация запущена";
        info.line2 = "Ожидание данных от rclone…";
    }
    return info;
}

function derive(raw, hasData, helperError, nowMs) {
    const now = toNumber(nowMs, Date.now());
    const model = defaultModel();
    const source = raw && typeof raw === "object" ? raw : {};

    if (!hasData) {
        if (helperError) {
            model.kind = "error";
            model.statusLabel = "Ошибка";
            model.statusHeading = "Нет связи с помощником";
            model.lastDetail = truncate(helperError, 400);
            model.error = true;
            model.tooltip = "Rclone Drive: " + truncate(helperError, 240);
            model.compactTooltip = model.tooltip;
        } else {
            model.kind = "idle";
            model.statusLabel = "Загрузка";
            model.statusHeading = "Загрузка…";
            model.tooltip = "Google Drive · загрузка данных…";
            model.compactTooltip = model.tooltip;
        }
        return model;
    }

    if (source.ok === false) {
        const message = truncate(source.error || helperError || "Помощник вернул ошибку", 400);
        model.kind = "error";
        model.statusLabel = "Ошибка";
        model.statusHeading = "Ошибка помощника";
        model.lastDetail = message;
        model.error = true;
        model.tooltip = "Rclone Drive: " + truncate(message, 240);
        model.compactTooltip = model.tooltip;
        return model;
    }

    const svc = source.service || {};
    const timer = source.timer || {};
    const paths = source.paths || {};
    const features = source.features || {};
    const last = source.last && typeof source.last === "object" ? source.last : null;
    const current = source.current && typeof source.current === "object" ? source.current : null;

    const serviceName = String(svc.name || "");
    const timerName = String(timer.name || "");
    const remote = String(paths.remote || "");
    const folder = String(paths.folder || "");
    const folderDisplay = String(paths.folderDisplay || folder);

    model.available = true;
    model.serviceName = serviceName;
    model.timerName = timerName;
    model.remote = remote;
    model.folder = folder;
    model.locationLine = [remote, folderDisplay].filter(function(part) { return part.length > 0; }).join(" · ");
    model.hasFolder = !!folder && features.folderExists !== false;
    model.hasRcloneView = !!features.rcloneView;
    model.hasLogs = !!features.logs;

    applyQuota(model, source, now);

    const loadState = String(svc.loadState || "loaded");
    if (loadState !== "loaded") {
        const problem = truncate(source.problem || ("Служба " + serviceName + " не найдена в systemd"), 400);
        model.kind = "error";
        model.statusLabel = "Ошибка";
        model.statusHeading = "Служба не найдена";
        model.lastDetail = problem;
        model.error = true;
        model.serviceMissing = true;
        model.timerAvailable = false;
        model.canSync = false;
        const tip = ["Служба не найдена", problem];
        if (model.quotaAvailable) {
            tip.push("Хранилище: " + model.quotaLine);
        }
        model.tooltip = tip.join("\n");
        model.compactTooltip = model.tooltip;
        return model;
    }

    const running = !!svc.running;
    const serviceFailed = !!svc.failed;
    const timerAvailable = !!timer.available;
    const timerActive = !!timer.active;
    const exitCode = svc.exitCode === null || svc.exitCode === undefined ? null : toNumber(svc.exitCode, null);
    const lastStatus = last ? String(last.status || "") : "";
    const lastFailed = !!last && lastStatus === "failed" && !running;
    const failed = serviceFailed || lastFailed;

    let kind = "idle";
    if (running) {
        kind = "syncing";
    } else if (failed) {
        kind = "error";
    } else if (timerAvailable) {
        if (!timerActive) {
            kind = "paused";
        } else if (last && lastStatus === "success") {
            kind = "synced";
        } else if (last && lastStatus === "failed") {
            kind = "error";
        } else {
            kind = "idle";
        }
    } else if (last && lastStatus === "success") {
        kind = "synced";
    } else if (last && lastStatus === "failed") {
        kind = "error";
    }

    model.kind = kind;
    model.running = running;
    model.paused = kind === "paused";
    model.error = kind === "error";
    model.timerAvailable = timerAvailable;

    if (kind === "syncing") {
        model.statusLabel = "Синхронизация";
        model.statusHeading = "Идёт синхронизация";
    } else if (kind === "synced") {
        model.statusLabel = "Синхронизировано";
        model.statusHeading = "Последняя синхронизация";
    } else if (kind === "error") {
        model.statusLabel = "Ошибка";
        model.statusHeading = "Ошибка синхронизации";
    } else if (kind === "paused") {
        model.statusLabel = "Пауза";
        model.statusHeading = "Автосинхронизация на паузе";
    } else {
        model.statusLabel = "Ожидание";
        model.statusHeading = "Ожидание первого запуска";
    }

    let elapsedMs = 0;
    if (kind === "syncing") {
        const progress = progressFor(current, now);
        elapsedMs = progress.elapsedMs;
        model.showProgress = true;
        model.progressFraction = progress.fraction;
        model.progressIndeterminate = progress.indeterminate;
        model.progressLine = progress.line1;
        model.progressLine2 = progress.line2;
        model.nextText = formatElapsed(elapsedMs);
    } else {
        if (timerAvailable && timerActive) {
            if (toNumber(timer.nextRunAt, 0) > 0) {
                model.nextText = formatRelativeFuture(timer.nextRunAt, now);
            }
        } else if (timerAvailable && !timerActive && kind !== "paused") {
            model.nextText = "пауза";
        }
    }

    if (last) {
        const whenSource = toNumber(last.startedAt, 0) || toNumber(last.finishedAt, 0);
        const when = formatLastWhen(whenSource, now);
        const duration = last.durationMs !== null && last.durationMs !== undefined && isFinite(Number(last.durationMs))
            ? formatDuration(last.durationMs)
            : "";
        if (when) {
            let prefix = "Последняя: ";
            if (kind === "synced") {
                prefix = "";
            } else if (kind === "error") {
                prefix = "Последняя попытка: ";
            }
            model.lastLine = prefix + when + (duration ? " · " + duration : "");
        }
    } else if (!running && (kind === "idle" || kind === "paused")) {
        model.lastLine = "Синхронизаций ещё не было";
    }

    if (kind === "error") {
        let errorText = "";
        if (last && last.error) {
            errorText = String(last.error);
        } else if (svc.error) {
            errorText = String(svc.error);
        }
        if (!errorText && exitCode !== null && exitCode !== 0) {
            errorText = "Служба завершилась с кодом " + exitCode + ".";
        }
        if (!errorText && svc.result && svc.result !== "success") {
            errorText = "Служба завершилась с результатом «" + svc.result + "».";
        }
        if (!errorText) {
            errorText = "Синхронизация завершилась с ошибкой. Подробности — в журнале.";
        }
        model.lastDetail = truncate(errorText, 500);
    } else if (last && lastStatus === "success") {
        model.lastDetail = describeLastStats(last.stats);
    }

    model.syncButtonText = running ? "Синхронизация…" : (kind === "error" ? "Повторить" : "Синхронизировать");
    model.syncButtonIcon = (running || kind === "error") ? "view-refresh" : "folder-sync";
    model.canSync = !running && !!serviceName;
    model.timerIcon = model.paused ? "media-playback-start" : "media-playback-pause";
    model.timerTooltip = model.paused ? "Возобновить автосинхронизацию" : "Приостановить автосинхронизацию";

    const tip = [];
    if (kind === "syncing") {
        tip.push("Идёт синхронизация · " + formatElapsed(elapsedMs));
        if (model.progressLine) {
            tip.push(model.progressLine);
        }
        if (model.progressLine2) {
            tip.push(model.progressLine2);
        }
    } else if (kind === "error") {
        tip.push("Ошибка синхронизации");
        if (model.lastDetail) {
            tip.push(truncate(model.lastDetail, 180));
        }
        if (last && lastLineTime(last)) {
            tip.push(model.lastLine);
        }
    } else if (kind === "synced") {
        const lastTime = last ? (toNumber(last.finishedAt, 0) || toNumber(last.startedAt, 0)) : 0;
        tip.push("Синхронизировано" + (lastTime > 0 ? " · " + formatRelativePast(lastTime, now) : ""));
        if (model.lastDetail) {
            tip.push(model.lastDetail);
        }
    } else if (kind === "paused") {
        tip.push("Автосинхронизация на паузе");
        if (model.lastLine) {
            tip.push(model.lastLine);
        }
    } else {
        tip.push("Ожидание первого запуска");
    }

    if (timerAvailable) {
        if (timerActive && toNumber(timer.nextRunAt, 0) > 0) {
            tip.push("Следующая: " + formatRelativeFuture(timer.nextRunAt, now) + " (" + formatClock(timer.nextRunAt) + ")");
        } else if (!timerActive) {
            tip.push("Автосинхронизация на паузе");
        }
    }
    if (model.quotaAvailable) {
        tip.push("Хранилище: " + model.quotaLine);
    }

    model.tooltip = tip.join("\n");
    model.compactTooltip = model.tooltip;
    return model;
}

function lastLineTime(last) {
    return toNumber(last.startedAt, 0) > 0 || toNumber(last.finishedAt, 0) > 0;
}
