import QtQuick

import org.kde.kirigami as Kirigami
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasmoid
import org.kde.plasma.plasma5support as P5Support

import "logic.js" as Logic

PlasmoidItem {
    id: root

    // ------------------------------------------------------------------
    // Configuration
    // ------------------------------------------------------------------

    readonly property string serviceUnit: String(Plasmoid.configuration.serviceUnit || "rclone-bisync.service").trim()
    readonly property string timerUnit: String(Plasmoid.configuration.timerUnit || "rclone-bisync.timer").trim()
    readonly property string configuredRemote: String(Plasmoid.configuration.remote || "").trim()
    readonly property string configuredFolder: String(Plasmoid.configuration.localFolder || "").trim()
    readonly property int pollInterval: Math.max(1000, Math.round((Number(Plasmoid.configuration.pollSeconds) || 2) * 1000))
    readonly property bool detailsCollapsed: Plasmoid.configuration.collapsed === undefined
        ? true
        : !!Plasmoid.configuration.collapsed

    readonly property string configKey: [serviceUnit, timerUnit, configuredRemote, configuredFolder].join("\n")
    onConfigKeyChanged: {
        root.raw = ({});
        root.hasData = false;
        root.helperError = "";
        root.actionError = "";
    }

    onDetailsCollapsedChanged: {
        root.nowMs = Date.now();
    }

    // ------------------------------------------------------------------
    // Helper process plumbing
    // ------------------------------------------------------------------

    readonly property string helperScript: {
        let path = Qt.resolvedUrl("../tools/rclone-drive-helper.py").toString();
        if (path.indexOf("file://") === 0) {
            path = decodeURIComponent(path.substring(7));
        }
        return path;
    }
    property int pokeCounter: 0
    readonly property string statusQuery: buildStatusCommand()

    function shellQuote(value) {
        const quote = "'";
        const escapedQuote = quote + String.fromCharCode(92) + quote + quote;
        return quote + String(value).split(quote).join(escapedQuote) + quote;
    }

    function baseArguments() {
        const parts = ["python3", shellQuote(helperScript)];
        if (serviceUnit.length > 0) {
            parts.push("--service", shellQuote(serviceUnit));
        }
        if (timerUnit.length > 0) {
            parts.push("--timer", shellQuote(timerUnit));
        }
        if (configuredRemote.length > 0) {
            parts.push("--remote", shellQuote(configuredRemote));
        }
        if (configuredFolder.length > 0) {
            parts.push("--folder", shellQuote(configuredFolder));
        }
        return parts;
    }

    function buildStatusCommand() {
        const parts = baseArguments();
        parts.push("--nonce", shellQuote(String(pokeCounter)));
        parts.push("status");
        return parts.join(" ");
    }

    function buildActionCommand(name) {
        const parts = baseArguments();
        parts.push("action", name);
        return parts.join(" ");
    }

    function exitCodeOf(data) {
        if (data["exit status"] !== undefined) {
            return data["exit status"];
        }
        if (data["exit code"] !== undefined) {
            return data["exit code"];
        }
        return "?";
    }

    function consumeStatus(data) {
        const stdout = String(data["stdout"] || "").trim();
        if (stdout.length === 0) {
            const stderr = String(data["stderr"] || "").trim();
            root.raw = ({});
            root.hasData = false;
            root.helperError = stderr.length > 0
                ? stderr.slice(0, 500)
                : "Помощник не вернул данные (код " + exitCodeOf(data) + ").";
            return;
        }
        try {
            const parsed = JSON.parse(stdout);
            root.raw = parsed;
            root.hasData = true;
            root.helperError = "";
        } catch (error) {
            root.raw = ({});
            root.hasData = false;
            root.helperError = "Некорректный ответ помощника: " + String(error).slice(0, 200);
        }
    }

    function consumeActionResult(name, data) {
        actionTimeoutTimer.stop();
        let parsed = null;
        const stdout = String(data["stdout"] || "").trim();
        if (stdout.length > 0) {
            try {
                parsed = JSON.parse(stdout);
            } catch (error) {
                parsed = null;
            }
        }
        if (!parsed) {
            const stderr = String(data["stderr"] || "").trim();
            root.actionError = stderr.length > 0
                ? stderr.slice(0, 500)
                : "Действие «" + name + "» не вернуло ответ (код " + exitCodeOf(data) + ").";
        } else if (parsed.ok === false) {
            root.actionError = String(parsed.error || "Не удалось выполнить действие.").slice(0, 500);
        } else {
            root.actionError = "";
        }
        root.actionBusy = "";
        pokeTimer.restart();
        if (root.actionError.length > 0) {
            clearActionErrorTimer.restart();
        }
    }

    function runAction(name) {
        if (root.actionBusy.length > 0) {
            return;
        }
        root.actionError = "";
        clearActionErrorTimer.stop();
        root.actionBusy = name;
        const command = buildActionCommand(name);
        switch (name) {
        case "sync":
            syncSource.connectedSources = [command];
            break;
        case "pause":
            pauseSource.connectedSources = [command];
            break;
        case "resume":
            resumeSource.connectedSources = [command];
            break;
        case "refresh":
            refreshSource.connectedSources = [command];
            break;
        case "open-folder":
            openFolderSource.connectedSources = [command];
            break;
        case "open-app":
            openAppSource.connectedSources = [command];
            break;
        case "logs":
            logsSource.connectedSources = [command];
            break;
        default:
            root.actionBusy = "";
            root.actionError = "Неизвестное действие: " + name;
            clearActionErrorTimer.restart();
            return;
        }
        actionTimeoutTimer.restart();
        pokeTimer.restart();
    }

    function refreshNow() {
        root.nowMs = Date.now();
        root.pokeCounter += 1;
    }

    // On the desktop, Plasma keeps a widget's saved geometry and does not shrink
    // it when the content becomes smaller. Re-ask the desktop layout manager to
    // fit the widget when the card is expanded/collapsed by the user.
    function desktopContainer() {
        if (Plasmoid.formFactor !== PlasmaCore.Types.Planar) {
            return null;
        }
        let item = root.parent;
        for (let depth = 0; item && depth < 8; depth += 1) {
            try {
                if (item.layout && item.key !== undefined && item.applet !== undefined) {
                    return item;
                }
            } catch (error) {
                // Not an AppletContainer; keep walking up.
            }
            item = item.parent;
        }
        return null;
    }

    function fitDesktopWidgetToContent() {
        const container = root.desktopContainer();
        const representation = root.fullRepresentationItem;
        if (!container || !representation) {
            return false;
        }
        const layout = container.layout;
        const minimumWidth = Number(representation.contentMinimumWidthHint);
        const preferredHeight = Number(representation.contentHeightHint);
        if (!layout || !(minimumWidth > 0) || !(preferredHeight > 0)) {
            return false;
        }
        const horizontalPadding = Number(container.leftPadding || 0) + Number(container.rightPadding || 0);
        const verticalPadding = Number(container.topPadding || 0) + Number(container.bottomPadding || 0);
        // Keep the width chosen by the user/layout whenever the card still
        // fits; only the height follows the collapsed/expanded content.
        const minimumContainerWidth = Math.ceil(minimumWidth + horizontalPadding);
        if (container.width < minimumContainerWidth) {
            container.width = minimumContainerWidth;
        }
        container.height = Math.ceil(preferredHeight + verticalPadding);
        layout.positionItem(container);
        layout.save();
        return true;
    }

    // ------------------------------------------------------------------
    // State and derived presentation model
    // ------------------------------------------------------------------

    property var raw: ({})
    property bool hasData: false
    property string helperError: ""
    property string actionError: ""
    property string actionBusy: ""
    property double nowMs: Date.now()

    readonly property var model: Logic.derive(raw, hasData, helperError, nowMs)
    readonly property color statusColor: {
        switch (model.kind) {
        case "synced":
            return Kirigami.Theme.positiveTextColor;
        case "syncing":
            return Kirigami.Theme.highlightColor;
        case "error":
            return Kirigami.Theme.negativeTextColor;
        case "paused":
            return Kirigami.Theme.neutralTextColor;
        default:
            return Kirigami.Theme.disabledTextColor;
        }
    }
    readonly property color quotaColor: {
        switch (model.quotaTone) {
        case "error":
            return Kirigami.Theme.negativeTextColor;
        case "warn":
            return Kirigami.Theme.neutralTextColor;
        case "busy":
            return Kirigami.Theme.highlightColor;
        default:
            return Kirigami.Theme.disabledTextColor;
        }
    }

    // ------------------------------------------------------------------
    // Plasmoid properties
    // ------------------------------------------------------------------

    Plasmoid.title: "Google Drive"
    Plasmoid.backgroundHints: PlasmaCore.Types.DefaultBackground | PlasmaCore.Types.ConfigurableBackground
    preferredRepresentation: Plasmoid.formFactor === PlasmaCore.Types.Planar ? fullRepresentation : null

    toolTipMainText: "Google Drive"
    toolTipSubText: model.tooltip

    compactRepresentation: CompactRepresentation {
        model: root.model
        statusColor: root.statusColor
    }

    fullRepresentation: FullRepresentation {
        model: root.model
        statusColor: root.statusColor
        quotaColor: root.quotaColor
        actionError: root.actionError
        actionRunning: root.actionBusy.length > 0
        collapsed: root.detailsCollapsed

        onToggleCollapsedRequested: {
            Plasmoid.configuration.collapsed = !root.detailsCollapsed;
            root.nowMs = Date.now();
        }
        onSyncRequested: root.runAction("sync")
        onToggleTimerRequested: root.runAction(root.model.paused ? "resume" : "pause")
        onRefreshRequested: root.runAction("refresh")
        onOpenFolderRequested: root.runAction("open-folder")
        onOpenAppRequested: root.runAction("open-app")
        onLogsRequested: root.runAction("logs")
    }

    onExpandedChanged: function(expanded) {
        if (expanded) {
            root.refreshNow();
        }
    }

    // ------------------------------------------------------------------
    // Polling and timers
    // ------------------------------------------------------------------

    P5Support.DataSource {
        id: statusSource
        engine: "executable"
        interval: root.pollInterval
        connectedSources: [root.statusQuery]
        onNewData: function(sourceName, data) {
            if (sourceName !== root.statusQuery) {
                return;
            }
            root.consumeStatus(data);
        }
    }

    P5Support.DataSource {
        id: syncSource
        engine: "executable"
        connectedSources: []
        onNewData: function(sourceName, data) {
            syncSource.connectedSources = [];
            root.consumeActionResult("sync", data);
        }
    }

    P5Support.DataSource {
        id: pauseSource
        engine: "executable"
        connectedSources: []
        onNewData: function(sourceName, data) {
            pauseSource.connectedSources = [];
            root.consumeActionResult("pause", data);
        }
    }

    P5Support.DataSource {
        id: resumeSource
        engine: "executable"
        connectedSources: []
        onNewData: function(sourceName, data) {
            resumeSource.connectedSources = [];
            root.consumeActionResult("resume", data);
        }
    }

    P5Support.DataSource {
        id: refreshSource
        engine: "executable"
        connectedSources: []
        onNewData: function(sourceName, data) {
            refreshSource.connectedSources = [];
            root.consumeActionResult("refresh", data);
        }
    }

    P5Support.DataSource {
        id: openFolderSource
        engine: "executable"
        connectedSources: []
        onNewData: function(sourceName, data) {
            openFolderSource.connectedSources = [];
            root.consumeActionResult("open-folder", data);
        }
    }

    P5Support.DataSource {
        id: openAppSource
        engine: "executable"
        connectedSources: []
        onNewData: function(sourceName, data) {
            openAppSource.connectedSources = [];
            root.consumeActionResult("open-app", data);
        }
    }

    P5Support.DataSource {
        id: logsSource
        engine: "executable"
        connectedSources: []
        onNewData: function(sourceName, data) {
            logsSource.connectedSources = [];
            root.consumeActionResult("logs", data);
        }
    }

    Timer {
        interval: 1000
        running: true
        repeat: true
        triggeredOnStart: true
        onTriggered: root.nowMs = Date.now()
    }

    // Plasma's desktop layout keeps a manually saved widget size and does not
    // follow Layout.preferredHeight changes. Whenever the card's content height
    // changes (expand/collapse, status loaded, error shown), refit the desktop
    // container to the new height after a short debounce.
    Connections {
        target: root.fullRepresentationItem
        function onContentHeightHintChanged() {
            if (Plasmoid.formFactor === PlasmaCore.Types.Planar && root.desktopContainer()) {
                desktopFitTimer.restart();
            }
        }
    }

    Timer {
        id: desktopFitTimer
        interval: 80
        repeat: false
        onTriggered: root.fitDesktopWidgetToContent()
    }

    // Initial fallback for widgets placed before the collapsed mode existed.
    Timer {
        id: initialFitTimer
        interval: 900
        running: true
        repeat: false
        onTriggered: {
            if (Plasmoid.formFactor === PlasmaCore.Types.Planar && root.desktopContainer()) {
                root.fitDesktopWidgetToContent();
            }
        }
    }

    Timer {
        id: pokeTimer
        interval: 300
        repeat: false
        onTriggered: root.refreshNow()
    }

    Timer {
        id: actionTimeoutTimer
        interval: 12000
        repeat: false
        onTriggered: {
            root.actionBusy = "";
            root.actionError = "Действие не ответило вовремя.";
            clearActionErrorTimer.restart();
        }
    }

    Timer {
        id: clearActionErrorTimer
        interval: 8000
        repeat: false
        onTriggered: {
            if (root.actionBusy.length === 0) {
                root.actionError = "";
            }
        }
    }
}
