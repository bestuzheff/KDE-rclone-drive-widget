import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts

import org.kde.kcmutils as KCM
import org.kde.kirigami as Kirigami

KCM.SimpleKCM {
    id: page

    property alias cfg_serviceUnit: serviceField.text
    property alias cfg_timerUnit: timerField.text
    property alias cfg_remote: remoteField.text
    property alias cfg_localFolder: folderField.text
    property alias cfg_pollSeconds: pollSpin.value
    property alias cfg_collapsed: collapsedCheck.checked

    Kirigami.FormLayout {
        wideMode: true

        QQC2.TextField {
            id: serviceField
            Kirigami.FormData.label: "Служба systemd:"
            placeholderText: "rclone-bisync.service"
            Layout.preferredWidth: Kirigami.Units.gridUnit * 22
        }

        QQC2.TextField {
            id: timerField
            Kirigami.FormData.label: "Таймер systemd:"
            placeholderText: "rclone-bisync.timer"
            Layout.preferredWidth: Kirigami.Units.gridUnit * 22
        }

        QQC2.TextField {
            id: remoteField
            Kirigami.FormData.label: "Remote rclone:"
            placeholderText: "определить из службы"
            Layout.preferredWidth: Kirigami.Units.gridUnit * 22
        }

        QQC2.TextField {
            id: folderField
            Kirigami.FormData.label: "Локальная папка:"
            placeholderText: "определить из службы"
            Layout.preferredWidth: Kirigami.Units.gridUnit * 22
        }

        QQC2.SpinBox {
            id: pollSpin
            Kirigami.FormData.label: "Обновлять статус:"
            from: 1
            to: 60
            stepSize: 1
            editable: true
            textFromValue: function(value) { return value + " с"; }
            valueFromText: function(text) { return parseInt(text, 10) || 2; }
        }

        QQC2.CheckBox {
            id: collapsedCheck
            Kirigami.FormData.label: "Вид:"
            text: "Свёрнутый — только статус и основные кнопки"
        }

        QQC2.Label {
            Layout.preferredWidth: Kirigami.Units.gridUnit * 22
            Layout.maximumWidth: Kirigami.Units.gridUnit * 22
            wrapMode: Text.WordWrap
            font: Kirigami.Theme.smallFont
            opacity: 0.75
            text: "Remote и локальную папку можно не указывать: виджет возьмёт их из команды службы (rclone bisync <папка> <remote>:). Квота хранилища обновляется в фоне и кэшируется на 5 минут."
        }
    }
}
