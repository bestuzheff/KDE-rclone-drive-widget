import QtQuick
import QtQuick.Layouts

import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PC3
import org.kde.plasma.extras as PlasmaExtras

Item {
    id: page

    property var model: ({})
    property color statusColor: Kirigami.Theme.textColor
    property color quotaColor: Kirigami.Theme.highlightColor
    property string actionError: ""
    property bool actionRunning: false
    property bool collapsed: true

    signal toggleCollapsedRequested()
    signal syncRequested()
    signal toggleTimerRequested()
    signal refreshRequested()
    signal openFolderRequested()
    signal openAppRequested()
    signal logsRequested()

    readonly property real outerMargin: Kirigami.Units.largeSpacing
    readonly property real cardPadding: Kirigami.Units.largeSpacing
    readonly property color cardColor: Qt.rgba(
        Kirigami.Theme.textColor.r,
        Kirigami.Theme.textColor.g,
        Kirigami.Theme.textColor.b,
        0.055
    )
    readonly property color cardBorderColor: Qt.rgba(
        Kirigami.Theme.textColor.r,
        Kirigami.Theme.textColor.g,
        Kirigami.Theme.textColor.b,
        0.11
    )

    Layout.minimumWidth: Kirigami.Units.gridUnit * 19
    Layout.preferredWidth: Kirigami.Units.gridUnit * 20
    Layout.minimumHeight: mainColumn.implicitHeight + outerMargin * 2
    Layout.preferredHeight: mainColumn.implicitHeight + outerMargin * 2

    // Exposed as plain properties so the desktop layout migration code in
    // main.qml can read the current size hints from JavaScript.
    readonly property real contentMinimumWidthHint: Layout.minimumWidth
    readonly property real contentHeightHint: Layout.preferredHeight

    ColumnLayout {
        id: mainColumn
        anchors.fill: parent
        anchors.margins: page.outerMargin
        spacing: Kirigami.Units.smallSpacing * 2

        // Header: icon, title, location and status pill
        RowLayout {
            Layout.fillWidth: true
            spacing: Kirigami.Units.smallSpacing

            Kirigami.Icon {
                source: "folder-cloud"
                implicitWidth: Kirigami.Units.iconSizes.medium
                implicitHeight: Kirigami.Units.iconSizes.medium
                Layout.alignment: Qt.AlignVCenter
            }

            ColumnLayout {
                Layout.fillWidth: true
                spacing: 0

                PlasmaExtras.Heading {
                    level: 4
                    text: "Google Drive"
                    elide: Text.ElideRight
                    Layout.fillWidth: true
                }

                PC3.Label {
                    Layout.fillWidth: true
                    text: page.model.locationLine || " "
                    font: Kirigami.Theme.smallFont
                    opacity: 0.7
                    elide: Text.ElideMiddle
                }
            }

            Rectangle {
                Layout.alignment: Qt.AlignVCenter
                implicitWidth: pillRow.implicitWidth + Kirigami.Units.largeSpacing * 2
                implicitHeight: pillRow.implicitHeight + Kirigami.Units.smallSpacing * 2
                radius: height / 2
                color: Qt.rgba(
                    page.statusColor.r,
                    page.statusColor.g,
                    page.statusColor.b,
                    0.16
                )

                RowLayout {
                    id: pillRow
                    anchors.centerIn: parent
                    spacing: Kirigami.Units.smallSpacing

                    Rectangle {
                        width: 6
                        height: 6
                        radius: 3
                        color: page.statusColor
                        Layout.alignment: Qt.AlignVCenter
                    }

                    PC3.Label {
                        text: page.model.statusLabel || "—"
                        color: page.statusColor
                        font.pointSize: Kirigami.Theme.smallFont.pointSize
                        font.bold: true
                    }
                }
            }

            IconButton {
                id: collapseButton
                icon.name: page.collapsed ? "arrow-down" : "arrow-up"
                iconSize: Kirigami.Units.iconSizes.small
                implicitWidth: Kirigami.Units.iconSizes.smallMedium + Kirigami.Units.smallSpacing
                implicitHeight: Kirigami.Units.iconSizes.smallMedium + Kirigami.Units.smallSpacing
                tooltipText: page.collapsed ? "Развернуть подробности" : "Свернуть"
                Layout.alignment: Qt.AlignVCenter
                onClicked: page.toggleCollapsedRequested()
            }
        }

        // Main status card
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: statusColumn.implicitHeight + page.cardPadding * 2
            color: page.cardColor
            radius: Kirigami.Units.smallSpacing
            border.width: 1
            border.color: page.cardBorderColor

            ColumnLayout {
                id: statusColumn
                anchors.fill: parent
                anchors.margins: page.cardPadding
                spacing: Kirigami.Units.smallSpacing

                RowLayout {
                    Layout.fillWidth: true
                    spacing: Kirigami.Units.smallSpacing

                    PC3.Label {
                        Layout.fillWidth: true
                        text: page.model.statusHeading || ""
                        color: page.model.error ? page.statusColor : Kirigami.Theme.textColor
                        font.bold: true
                        elide: Text.ElideRight
                    }

                    PC3.Label {
                        visible: text.length > 0
                        text: page.model.nextText || ""
                        font: Kirigami.Theme.smallFont
                        opacity: 0.75
                        horizontalAlignment: Text.AlignRight
                    }
                }

                // Live progress while rclone is running
                ColumnLayout {
                    visible: !!page.model.showProgress
                    Layout.fillWidth: true
                    spacing: Kirigami.Units.smallSpacing

                    Meter {
                        Layout.fillWidth: true
                        value: page.model.progressFraction || 0
                        indeterminate: !!page.model.progressIndeterminate
                        color: page.statusColor
                    }

                    PC3.Label {
                        Layout.fillWidth: true
                        visible: text.length > 0
                        text: page.model.progressLine || ""
                        elide: Text.ElideRight
                    }

                    PC3.Label {
                        Layout.fillWidth: true
                        visible: text.length > 0
                        text: page.model.progressLine2 || ""
                        font: Kirigami.Theme.smallFont
                        opacity: 0.75
                        elide: Text.ElideRight
                    }
                }

                // Result of the last completed run
                ColumnLayout {
                    visible: !page.model.showProgress
                    Layout.fillWidth: true
                    spacing: Kirigami.Units.smallSpacing / 2

                    PC3.Label {
                        Layout.fillWidth: true
                        visible: text.length > 0
                        text: page.model.lastLine || ""
                        elide: Text.ElideRight
                    }

                    PC3.Label {
                        Layout.fillWidth: true
                        visible: text.length > 0 && (!page.collapsed || !!page.model.error)
                        text: page.model.lastDetail || ""
                        color: page.model.error ? page.statusColor : Kirigami.Theme.textColor
                        opacity: page.model.error ? 1.0 : 0.78
                        font: Kirigami.Theme.smallFont
                        wrapMode: Text.Wrap
                        maximumLineCount: page.model.error ? (page.collapsed ? 3 : 4) : 2
                        elide: Text.ElideRight
                    }
                }
            }
        }

        // Google Drive storage quota (hidden in the collapsed view)
        Rectangle {
            visible: !page.collapsed
            Layout.fillWidth: true
            Layout.preferredHeight: quotaColumn.implicitHeight + page.cardPadding * 2
            color: page.cardColor
            radius: Kirigami.Units.smallSpacing
            border.width: 1
            border.color: page.cardBorderColor

            ColumnLayout {
                id: quotaColumn
                anchors.fill: parent
                anchors.margins: page.cardPadding
                spacing: Kirigami.Units.smallSpacing

                RowLayout {
                    Layout.fillWidth: true
                    spacing: Kirigami.Units.smallSpacing

                    Kirigami.Icon {
                        source: "drive-harddisk"
                        implicitWidth: Kirigami.Units.iconSizes.small
                        implicitHeight: Kirigami.Units.iconSizes.small
                        opacity: 0.8
                        Layout.alignment: Qt.AlignVCenter
                    }

                    PC3.Label {
                        Layout.fillWidth: true
                        text: "Хранилище"
                        font.bold: true
                        elide: Text.ElideRight
                    }

                    PC3.Label {
                        text: page.model.quotaLine || ""
                        font: Kirigami.Theme.smallFont
                        opacity: 0.85
                        horizontalAlignment: Text.AlignRight
                    }

                    IconButton {
                        icon.name: "view-refresh"
                        iconSize: Kirigami.Units.iconSizes.small
                        implicitWidth: Kirigami.Units.iconSizes.smallMedium + Kirigami.Units.smallSpacing
                        implicitHeight: Kirigami.Units.iconSizes.smallMedium + Kirigami.Units.smallSpacing
                        tooltipText: page.model.quotaTooltip || "Обновить квоту"
                        enabled: !!page.model.quotaCanRefresh && !page.model.quotaRefreshing && !page.actionRunning
                        onClicked: page.refreshRequested()
                    }
                }

                Meter {
                    visible: !!page.model.quotaBarVisible
                    Layout.fillWidth: true
                    value: page.model.quotaFraction || 0
                    indeterminate: !!page.model.quotaIndeterminate
                    color: page.quotaColor
                }

                PC3.Label {
                    Layout.fillWidth: true
                    visible: text.length > 0
                    text: page.model.quotaDetail || ""
                    font: Kirigami.Theme.smallFont
                    opacity: 0.72
                    elide: Text.ElideRight
                }

                PC3.Label {
                    Layout.fillWidth: true
                    visible: text.length > 0
                    text: page.model.quotaError || ""
                    color: Kirigami.Theme.negativeTextColor
                    font: Kirigami.Theme.smallFont
                    wrapMode: Text.Wrap
                    maximumLineCount: 2
                    elide: Text.ElideRight
                }
            }
        }

        // Action buttons
        RowLayout {
            Layout.fillWidth: true
            Layout.topMargin: Kirigami.Units.smallSpacing / 2
            spacing: Kirigami.Units.smallSpacing

            PC3.Button {
                Layout.fillWidth: true
                text: page.model.syncButtonText || "Синхронизировать"
                icon.name: page.model.syncButtonIcon || "folder-sync"
                enabled: !!page.model.canSync && !page.actionRunning
                onClicked: page.syncRequested()
            }

            IconButton {
                visible: !!page.model.timerAvailable
                icon.name: page.model.timerIcon || "media-playback-pause"
                tooltipText: page.model.timerTooltip || ""
                enabled: !!page.model.timerAvailable && !page.actionRunning
                onClicked: page.toggleTimerRequested()
            }

            IconButton {
                visible: !page.collapsed && !!page.model.hasFolder
                icon.name: "folder-open"
                tooltipText: "Открыть локальную папку"
                enabled: !page.actionRunning
                onClicked: page.openFolderRequested()
            }

            IconButton {
                visible: !page.collapsed && !!page.model.hasRcloneView
                icon.name: "folder-cloud"
                tooltipText: "Открыть RcloneView"
                enabled: !page.actionRunning
                onClicked: page.openAppRequested()
            }

            IconButton {
                visible: !page.collapsed && !!page.model.hasLogs
                icon.name: "utilities-terminal"
                tooltipText: "Открыть журнал синхронизации"
                enabled: !page.actionRunning
                onClicked: page.logsRequested()
            }
        }

        PC3.Label {
            Layout.fillWidth: true
            visible: page.actionError.length > 0
            text: page.actionError
            color: Kirigami.Theme.negativeTextColor
            font: Kirigami.Theme.smallFont
            wrapMode: Text.Wrap
            maximumLineCount: 3
            elide: Text.ElideRight
        }
    }
}
