// SPDX-License-Identifier: MIT
// Sound: the speaker equalizer with its presets and bands, whether the
// amplifiers' protection uses this tablet's calibration, and the vibration
// for notifications.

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
    Component.onDestruction: SpeakerProtection.active = false

    FormCard.FormHeader {
        visible: Sound.equalizerAvailable
        title: App.tr("Equalizer")
    }

    FormCard.FormSectionText {
        visible: Sound.equalizerAvailable
        text: App.tr("How the built-in speakers sound. Headphones and Bluetooth are not changed.")
    }

    Kirigami.InlineMessage {
        Layout.fillWidth: true
        Layout.margins: Kirigami.Units.largeSpacing
        visible: Sound.equalizerAvailable && !Sound.appliesLive
        type: Kirigami.MessageType.Warning
        text: "pw-cli could not be started, so the speakers were not changed now. "
            + "The saved choice is used the next time the audio service starts."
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
        visible: Sound.equalizerAvailable
        title: App.tr("Bands")
    }

    FormCard.FormSectionText {
        visible: Sound.equalizerAvailable
        text: App.tr("From -10 to +6 dB. Moving a band switches to Custom.")
    }

    FormCard.FormCard {
        visible: Sound.equalizerAvailable

        RowLayout {
            Layout.fillWidth: true
            Layout.margins: Kirigami.Units.largeSpacing
            spacing: Kirigami.Units.smallSpacing
            uniformCellSizes: true

            Repeater {
                model: Sound.bands

                ColumnLayout {
                    id: band

                    required property var modelData
                    required property int index

                    Layout.fillWidth: true
                    spacing: Kirigami.Units.smallSpacing

                    // Filling the width also lets the column grow: a layout
                    // is never wider than its widest child may be.
                    QQC2.Label {
                        Layout.fillWidth: true
                        horizontalAlignment: Text.AlignHCenter
                        text: slider.value.toFixed(1)
                    }

                    QQC2.Slider {
                        id: slider

                        Layout.alignment: Qt.AlignHCenter
                        Layout.preferredHeight: Kirigami.Units.gridUnit * 12
                        orientation: Qt.Vertical
                        from: Sound.minimumDb
                        to: Sound.maximumDb
                        stepSize: Sound.stepDb
                        snapMode: QQC2.Slider.SnapAlways
                        value: Sound.gains[band.index]
                        onMoved: Sound.setBand(band.index, value)
                        Accessible.name: band.modelData.name
                    }

                    QQC2.Label {
                        Layout.alignment: Qt.AlignHCenter
                        text: band.modelData.label
                        color: Kirigami.Theme.disabledTextColor
                        font: Kirigami.Theme.smallFont
                    }
                }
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
        consequence: "Nothing vibrates for a notification until it runs."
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
