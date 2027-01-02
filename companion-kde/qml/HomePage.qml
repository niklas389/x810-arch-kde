// SPDX-License-Identifier: MIT
// Home: which device this is and how it is doing; the rows of the upper card
// open the page with the details.

import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard
import GalaxyCompanion

FormCard.FormCardPage {
    // The readings are only refreshed while the page is on screen.
    onVisibleChanged: Home.active = visible
    Component.onCompleted: Home.active = visible
    Component.onDestruction: if (visible) Home.active = false

    ColumnLayout {
        Layout.fillWidth: true
        Layout.topMargin: Kirigami.Units.gridUnit
        spacing: Kirigami.Units.smallSpacing

        Kirigami.Icon {
            Layout.alignment: Qt.AlignHCenter
            Layout.preferredWidth: Kirigami.Units.iconSizes.enormous * 1.25
            Layout.preferredHeight: Layout.preferredWidth
            Layout.bottomMargin: Kirigami.Units.largeSpacing
            source: Home.device.icon
            Accessible.name: Home.device.kind
        }

        Kirigami.Heading {
            Layout.fillWidth: true
            Layout.leftMargin: Kirigami.Units.gridUnit
            Layout.rightMargin: Kirigami.Units.gridUnit
            text: Home.device.name
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.Wrap
        }

        QQC2.Label {
            Layout.fillWidth: true
            visible: text.length > 0
            text: Home.device.model
            color: Kirigami.Theme.disabledTextColor
            horizontalAlignment: Text.AlignHCenter
        }
    }

    FormCard.FormCard {
        Layout.topMargin: Kirigami.Units.gridUnit
        visible: battery.visible || Home.shows.pen || Home.shows.keyboard || check.visible

        LinkDelegate {
            id: battery

            visible: value.length > 0
            page: "battery"
            icon.name: "battery-good-symbolic"
            text: App.tr("Battery")
            description: Home.status.battery.note
            value: Home.status.battery.value
        }

        LinkDelegate {
            visible: value.length > 0
            page: "battery"
            icon.name: "weather-clear-night-symbolic"
            text: "Last sleep"
            description: Home.status.sleep.note
            value: Home.status.sleep.value
        }

        LinkDelegate {
            visible: Home.shows.pen
            page: "pen"
            icon.name: "input-tablet-symbolic"
            text: App.tr("S Pen")
            description: Pen.status.pen
            // Nothing in place of a level it has not read yet.
            value: Pen.status.battery.level > 0 ? Pen.status.battery.text : ""
        }

        LinkDelegate {
            visible: Home.shows.keyboard
            page: "keyboard"
            icon.name: "input-keyboard-symbolic"
            text: App.tr("Cover keyboard")
            value: CoverKeyboard.cover.connected ? App.tr("Connected") : App.tr("Disconnected")
        }

        LinkDelegate {
            id: check

            visible: value.length > 0
            page: "encryption"
            icon.name: "security-high-symbolic"
            text: "Startup check"
            description: Home.status.check.note
            value: Home.status.check.value
        }
    }

    FormCard.FormCard {
        Layout.topMargin: Kirigami.Units.gridUnit

        Repeater {
            model: Home.status.rows

            ValueDelegate {
                required property var modelData

                text: modelData.title
                description: modelData.note
                value: modelData.value
            }
        }
    }

    FormCard.FormSectionText {
        visible: text.length > 0
        text: Home.emptyNote
    }
}
