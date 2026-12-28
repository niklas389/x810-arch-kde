// SPDX-License-Identifier: MIT
// System: the torch, what a double press or a hold of the hardware buttons
// does, and USB data.

pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard
import GalaxyCompanion

FormCard.FormCardPage {
    onVisibleChanged: {
        if (visible) {
            System.sync();
        }
    }
    Component.onCompleted: System.sync()

    FormCard.FormHeader {
        visible: System.features.flashlight
        title: App.tr("Flashlight")
    }

    FormCard.FormSectionText {
        visible: System.features.flashlight
        text: App.tr("The camera flash as a torch.")
    }

    FormCard.FormCard {
        visible: System.features.flashlight

        FormCard.FormSwitchDelegate {
            icon.name: "flashlight-on-symbolic"
            text: App.tr("Flashlight")
            checked: System.flashlight.on
            onToggled: System.setFlashlightOn(checked)
        }

        FormCard.FormSliderDelegate {
            label: App.tr("Brightness")
            from: 1
            to: 255
            stepSize: 1
            value: System.flashlight.level
            onMoved: System.setFlashlightLevel(value)
        }
    }

    FormCard.FormHeader {
        title: App.tr("Buttons")
    }

    FormCard.FormSectionText {
        text: App.tr("Actions for a double press or a press and hold. Do nothing leaves the button exactly as it is.")
    }

    ServiceMessage {
        consequence: "The buttons keep their own behaviour until it runs."
    }

    FormCard.FormCard {
        Repeater {
            model: System.features.buttons

            ActionDelegate {
                required property var modelData

                setting: modelData.setting
                chooser: actionChooser
                text: modelData.title
                description: modelData.subtitle
            }
        }
    }

    FormCard.FormHeader {
        visible: System.features.usbData
        title: "USB"
    }

    FormCard.FormCard {
        visible: System.features.usbData

        FormCard.FormSwitchDelegate {
            enabled: !System.usbData.busy
            icon.name: "drive-removable-media-symbolic"
            text: App.tr("USB data")
            // Upstream's own sentence ends "Applies only while Fedora runs."
            description: "File access, USB debugging and USB devices over the USB-C port. "
                + "Charging always works. Applies only while Linux runs."
            checked: System.usbData.enabled
            onToggled: System.setUsbData(checked)
        }
    }

    ActionChooser {
        id: actionChooser
    }
}
