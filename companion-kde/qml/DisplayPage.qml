// SPDX-License-Identifier: MIT
// Display & touch: the screen's brightness and colours, and what the
// touchscreen does.

pragma ComponentBehavior: Bound

import QtQuick
import org.kde.kirigamiaddons.formcard as FormCard
import GalaxyCompanion

FormCard.FormCardPage {
    onVisibleChanged: {
        if (visible) {
            Display.sync();
        }
    }
    Component.onCompleted: Display.sync()

    FormCard.FormHeader {
        visible: Display.features.autoBrightness
        title: "Screen brightness"
    }

    FormCard.FormCard {
        visible: Display.features.autoBrightness

        FormCard.FormSwitchDelegate {
            icon.name: "video-display-brightness-symbolic"
            text: "Automatic brightness"
            description: "Follows the light around the tablet. "
                + "A brightness you set yourself becomes the level for that light."
            checked: Display.autoBrightness
            onToggled: Display.setAutoBrightness(checked)
        }

        FormCard.FormDelegateSeparator {}

        FormCard.FormButtonDelegate {
            icon.name: "edit-undo-symbolic"
            text: "Forget the learned brightness"
            description: Display.brightnessLearnedText
            enabled: Display.brightnessLearned
            onClicked: Display.resetAutoBrightness()
        }
    }

    FormCard.FormHeader {
        visible: Display.features.refreshRate
        title: "Refresh rate"
    }

    FormCard.FormCard {
        visible: Display.features.refreshRate

        FormCard.FormSwitchDelegate {
            icon.name: "battery-profile-powersave-symbolic"
            text: "Power-saving 60 Hz"
            description: "The built-in screen at 60 Hz in place of 120 Hz. "
                + "The tablet draws about 0.6 W less; motion is less smooth."
            checked: Display.savingRefresh
            onToggled: Display.setSavingRefresh(checked)
        }
    }

    FormCard.FormHeader {
        visible: Display.features.displayColour
        title: "Screen colours"
    }

    FormCard.FormSectionText {
        visible: Display.features.displayColour
        text: "For the built-in screen, as Screen mode on Android. "
            + "Natural is built from Samsung's tuning for this panel."
    }

    FormCard.FormCard {
        visible: Display.features.displayColour

        FormCard.FormRadioDelegate {
            text: "Vivid"
            description: "The panel's own, wide colours."
            checked: !Display.naturalColours
            onClicked: Display.setNaturalColours(false)
        }

        FormCard.FormRadioDelegate {
            text: "Natural"
            description: "Accurate sRGB colours, less saturated."
            checked: Display.naturalColours
            onClicked: Display.setNaturalColours(true)
        }
    }

    FormCard.FormHeader {
        visible: touchCard.visible
        title: App.tr("Touchscreen")
    }

    FormCard.FormCard {
        id: touchCard

        visible: Display.features.touchSensitivity || Battery.features.doubleTap

        FormCard.FormSwitchDelegate {
            visible: Display.features.touchSensitivity
            enabled: !Display.touchSensitivity.busy
            icon.name: "input-touchscreen-symbolic"
            text: App.tr("Increased touch sensitivity")
            description: App.tr("For screen protectors and gloves, as Touch sensitivity on Android. May register touches more easily.")
            checked: Display.touchSensitivity.enabled
            onToggled: Display.setTouchSensitivity(checked)
        }

        FormCard.FormDelegateSeparator {
            visible: Display.features.touchSensitivity && Battery.features.doubleTap
        }

        // The Battery bridge's: upstream keeps this choice with the charge settings.
        FormCard.FormSwitchDelegate {
            visible: Battery.features.doubleTap
            icon.name: "input-touchscreen-symbolic"
            text: App.tr("Double tap to wake")
            description: App.tr("Wake the tablet with a double tap on the screen. The touchscreen stays on in a low-power mode while asleep, which uses some battery.")
            checked: Battery.settings.doubleTap
            onToggled: Battery.setDoubleTap(checked)
        }
    }
}
