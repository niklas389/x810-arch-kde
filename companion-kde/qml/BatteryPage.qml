// SPDX-License-Identifier: MIT
// Battery: the live level and readings, the charge limit, fast charging and
// what stays on in sleep.

import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard
import GalaxyCompanion

FormCard.FormCardPage {
    // The readings are only refreshed while the page is on screen.
    onVisibleChanged: Battery.active = visible
    Component.onCompleted: Battery.active = visible
    Component.onDestruction: Battery.active = false

    ColumnLayout {
        Layout.fillWidth: true
        Layout.topMargin: Kirigami.Units.gridUnit
        Layout.leftMargin: Kirigami.Units.gridUnit * 2
        Layout.rightMargin: Kirigami.Units.gridUnit * 2
        spacing: Kirigami.Units.smallSpacing

        Kirigami.Heading {
            Layout.fillWidth: true
            text: Battery.readings.levelText
            horizontalAlignment: Text.AlignHCenter
        }

        QQC2.Label {
            Layout.fillWidth: true
            text: Battery.readings.status
            color: Kirigami.Theme.disabledTextColor
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.Wrap
        }

        QQC2.ProgressBar {
            Layout.fillWidth: true
            Layout.maximumWidth: Kirigami.Units.gridUnit * 30
            Layout.alignment: Qt.AlignHCenter
            from: 0
            to: 100
            value: Battery.readings.level
        }
    }

    FormCard.FormHeader {
        title: App.tr("Charging")
    }

    FormCard.FormCard {
        FormCard.FormTextDelegate {
            icon.name: "battery-full-charging-symbolic"
            text: App.tr("Charger")
            description: Battery.readings.charger
        }

        ValueDelegate {
            visible: value.length > 0
            icon.name: "speedometer-symbolic"
            text: App.tr("Battery power")
            description: App.tr("Positive while charging")
            value: Battery.readings.power
        }

        FormCard.FormSwitchDelegate {
            visible: Battery.features.fastCharge
            enabled: Battery.readings.fastChargePresent
            icon.name: "battery-profile-performance-symbolic"
            text: App.tr("Fast charging")
            description: Battery.features.fastChargeDescription
            checked: Battery.settings.fastCharge
            onToggled: Battery.setFastCharge(checked)

            trailing: QQC2.Label {
                text: Battery.readings.fastChargeState
                color: Kirigami.Theme.disabledTextColor
            }
        }
    }

    FormCard.FormHeader {
        visible: Battery.features.chargeLimit
        title: App.tr("Battery protection")
    }

    FormCard.FormSectionText {
        visible: Battery.features.chargeLimit
        text: App.tr("Stopping before a full charge makes the battery last longer, which helps a tablet that stays plugged in most of the time. Charging resumes 5 % below the limit.")
    }

    FormCard.FormCard {
        visible: Battery.features.chargeLimit

        FormCard.FormSwitchDelegate {
            id: limitSwitch

            text: App.tr("Limit charging")
            description: App.tr("Stop charging before the battery is full")
            checked: Battery.settings.limitEnabled
            onToggled: Battery.setChargeLimit(checked, limitLevel.currentIndex)
        }

        FormCard.FormComboBoxDelegate {
            id: limitLevel

            // The level only matters while limiting is on.
            visible: limitSwitch.checked
            text: App.tr("Charge up to")
            description: Battery.readings.levelNote
            model: Battery.features.levels
            currentIndex: Battery.settings.limitIndex
            onActivated: index => Battery.setChargeLimit(limitSwitch.checked, index)
        }
    }

    FormCard.FormHeader {
        visible: sleepCard.visible
        title: App.tr("Sleep")
    }

    FormCard.FormCard {
        id: sleepCard

        visible: Battery.features.doubleTap || Battery.features.wifiSleep

        FormCard.FormSwitchDelegate {
            visible: Battery.features.doubleTap
            icon.name: "input-touchscreen-symbolic"
            text: App.tr("Double tap to wake")
            description: App.tr("Wake the tablet with a double tap on the screen. The touchscreen stays on in a low-power mode while asleep, which uses some battery.")
            checked: Battery.settings.doubleTap
            onToggled: Battery.setDoubleTap(checked)
        }

        FormCard.FormComboBoxDelegate {
            // Our own texts: upstream has no translations for them.
            visible: Battery.features.wifiSleep
            text: "Wi-Fi while asleep"
            description: Battery.settings.wifiSleep
                ? "Wi-Fi stays connected in a low-power mode. The tablet is online at once when it wakes and can be woken over the network. Uses some battery."
                : "Wi-Fi is switched off and connects again after waking up. Uses the least battery."
            // In the order of setWifiSleep(): off, on.
            model: ["Off (saves the most battery)", "Stay connected (low power)"]
            currentIndex: Battery.settings.wifiSleep ? 1 : 0
            onActivated: index => Battery.setWifiSleep(index === 1)
        }
    }

    FormCard.FormHeader {
        title: App.tr("Details")
    }

    FormCard.FormSectionText {
        text: App.tr("Live readings from the fuel gauge and charger, refreshed every two seconds.")
    }

    FormCard.FormCard {
        Repeater {
            model: Battery.readings.details

            ValueDelegate {
                required property var modelData

                text: modelData.title
                value: modelData.value
            }
        }
    }
}
