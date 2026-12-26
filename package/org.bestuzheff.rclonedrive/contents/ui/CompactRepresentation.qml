import QtQuick
import QtQuick.Layouts

import org.kde.kirigami as Kirigami

Item {
    id: compact

    property var model: ({})
    property color statusColor: Kirigami.Theme.textColor

    readonly property string kind: model && model.kind ? model.kind : "unavailable"
    readonly property int iconSide: Kirigami.Units.iconSizes.medium

    Layout.minimumWidth: iconSide
    Layout.preferredWidth: iconSide
    Layout.minimumHeight: iconSide
    Layout.preferredHeight: iconSide

    Kirigami.Icon {
        anchors.fill: parent
        anchors.margins: Math.round(Kirigami.Units.smallSpacing / 2)
        source: "folder-cloud"
        opacity: compact.kind === "unavailable" ? 0.55 : 1.0
    }

    // Small status dot in the corner. It is the only compact indicator, so its
    // colour carries the state: green = synced, blue = syncing, red = error,
    // grey = paused/waiting.
    Rectangle {
        visible: compact.kind !== "unavailable"
        width: Math.max(9, Math.round(compact.height * 0.28))
        height: width
        radius: width / 2
        color: compact.statusColor
        border.width: 1
        border.color: Kirigami.Theme.backgroundColor
        anchors.right: parent.right
        anchors.bottom: parent.bottom
    }
}
