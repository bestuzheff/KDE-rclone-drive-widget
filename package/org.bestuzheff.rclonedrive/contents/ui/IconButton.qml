import QtQuick

import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PC3

PC3.ToolButton {
    id: control

    property string tooltipText: ""
    property int iconSize: Kirigami.Units.iconSizes.smallMedium

    icon.width: iconSize
    icon.height: iconSize
    implicitWidth: Kirigami.Units.iconSizes.medium + Kirigami.Units.smallSpacing
    implicitHeight: Kirigami.Units.iconSizes.medium + Kirigami.Units.smallSpacing
    Accessible.name: tooltipText

    PC3.ToolTip {
        text: control.tooltipText
        visible: control.hovered && text.length > 0
        delay: Kirigami.Units.toolTipDelay
        Kirigami.Theme.colorSet: Kirigami.Theme.Window
        Kirigami.Theme.inherit: false
    }
}
