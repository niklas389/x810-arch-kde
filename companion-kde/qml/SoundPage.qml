// SPDX-License-Identifier: MIT
// Sound: how the speakers sound, whether the amplifiers' protection uses this
// tablet's calibration, and the vibration for notifications.

import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard
import GalaxyCompanion

FormCard.FormCardPage {
    function showing() {
        if (visible) {
            Sound.reload();
        }
        SpeakerProtection.active = visible && SpeakerProtection.available;
    }

    onVisibleChanged: showing()
    Component.onCompleted: showing()
    Component.onDestruction: if (visible) SpeakerProtection.active = false

    FormCard.FormHeader {
        visible: Sound.equalizerAvailable
        title: "Sound quality"
    }

    FormCard.FormSectionText {
        visible: Sound.equalizerAvailable
        text: "Choose how the built-in speakers sound."
    }

    Kirigami.InlineMessage {
        Layout.fillWidth: true
        Layout.margins: Kirigami.Units.largeSpacing
        visible: Sound.equalizerAvailable && !Sound.appliesLive
        type: Kirigami.MessageType.Warning
        text: "Your selection couldn't be applied right away. It takes effect the next time you sign in."
    }

    FormCard.FormCard {
        visible: Sound.equalizerAvailable

        Repeater {
            model: Sound.presets

            FormCard.FormRadioDelegate {
                required property var modelData

                text: modelData.title
                description: modelData.subtitle
                checked: Sound.preset === modelData.key
                onToggled: Sound.selectPreset(modelData.key)
            }
        }
    }

    FormCard.FormHeader {
        visible: SpeakerProtection.available
        title: App.tr("Speaker protection")
    }

    FormCard.FormSectionText {
        visible: SpeakerProtection.available
        text: App.tr("The amplifiers' DSP protection, which keeps the speakers within safe temperature and movement using this tablet's factory calibration.")
    }

    FormCard.FormCard {
        visible: SpeakerProtection.available

        ValueDelegate {
            icon.name: "audio-speakers-symbolic"
            text: App.tr("Calibration")
            description: SpeakerProtection.report.subtitle
            value: SpeakerProtection.report.label
        }

        Repeater {
            model: SpeakerProtection.report.speakers

            ValueDelegate {
                required property var modelData

                text: modelData.title
                description: modelData.subtitle
                value: modelData.value
            }
        }
    }

    FormCard.FormHeader {
        visible: Sound.vibrationAvailable
        title: App.tr("Vibration")
    }

    ServiceMessage {
        visible: Sound.vibrationAvailable && Hardware.missing
        consequence: "The tablet doesn't vibrate for notifications."
    }

    FormCard.FormCard {
        visible: Sound.vibrationAvailable

        FormCard.FormSwitchDelegate {
            icon.name: "preferences-desktop-notification-symbolic"
            text: App.tr("Vibrate for notifications")
            description: App.tr("Feel a vibration when a new notification arrives.")
            checked: Preferences.values["notification-haptics-enabled"]
            onToggled: Preferences.setBoolean("notification-haptics-enabled", checked)
        }
    }
}
