import QtQuick

import org.kde.kirigami as Kirigami

Item {
    id: meter

    property real value: 0
    property bool indeterminate: false
    property color color: Kirigami.Theme.highlightColor

    implicitWidth: Kirigami.Units.gridUnit * 8
    implicitHeight: 6

    readonly property color trackColor: Qt.rgba(
        Kirigami.Theme.textColor.r,
        Kirigami.Theme.textColor.g,
        Kirigami.Theme.textColor.b,
        0.16
    )

    Rectangle {
        id: track
        anchors.fill: parent
        radius: height / 2
        color: meter.trackColor
    }

    Rectangle {
        visible: !meter.indeterminate
        anchors.left: parent.left
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        width: Math.round(parent.width * Math.max(0, Math.min(1, meter.value)))
        radius: height / 2
        color: meter.color
    }

    Rectangle {
        id: slider
        visible: meter.indeterminate
        width: Math.max(height, Math.round(meter.width * 0.34))
        height: meter.height
        radius: height / 2
        color: meter.color

        NumberAnimation on x {
            running: meter.indeterminate
            loops: Animation.Infinite
            from: 0
            to: Math.max(0, meter.width - slider.width)
            duration: 1300
            easing.type: Easing.InOutSine
        }
    }
}
