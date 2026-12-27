// SPDX-License-Identifier: MIT
// System: the torch, what a double press or a hold of the hardware buttons
// does, the screen's brightness and colours, and USB data.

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
        visible: System.features.touchSensitivity
        title: App.tr("Touchscreen")
    }

    FormCard.FormCard {
        visible: System.features.touchSensitivity

        FormCard.FormSwitchDelegate {
            enabled: !System.touchSensitivity.busy
            icon.name: "input-touchscreen-symbolic"
            text: App.tr("Increased touch sensitivity")
            description: App.tr("For screen protectors and gloves, as Touch sensitivity on Android. May register touches more easily.")
            checked: System.touchSensitivity.enabled
            onToggled: System.setTouchSensitivity(checked)
        }
    }

    FormCard.FormHeader {
        visible: System.features.autoBrightness
        title: "Screen brightness"
    }

    FormCard.FormCard {
        visible: System.features.autoBrightness

        FormCard.FormSwitchDelegate {
            icon.name: "video-display-brightness-symbolic"
            text: "Automatic brightness"
            description: "Follows the light around the tablet. "
                + "A brightness you set yourself becomes the level for that light."
            checked: System.autoBrightness
            onToggled: System.setAutoBrightness(checked)
        }
    }

    FormCard.FormHeader {
        visible: System.features.displayColour
        title: "Screen colours"
    }

    FormCard.FormSectionText {
        visible: System.features.displayColour
        text: "For the built-in screen, as Screen mode on Android. "
            + "Natural is built from Samsung's tuning for this panel."
    }

    FormCard.FormCard {
        visible: System.features.displayColour

        FormCard.FormRadioDelegate {
            text: "Vivid"
            description: "The panel's own, wide colours."
            checked: !System.naturalColours
            onClicked: System.setNaturalColours(false)
        }

        FormCard.FormRadioDelegate {
            text: "Natural"
            description: "Accurate sRGB colours, less saturated."
            checked: System.naturalColours
            onClicked: System.setNaturalColours(true)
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
