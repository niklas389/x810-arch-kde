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
        title: "Brightness"
    }

    FormCard.FormCard {
        visible: Display.features.autoBrightness

        FormCard.FormSwitchDelegate {
            icon.name: "video-display-brightness-symbolic"
            text: "Automatic brightness"
            description: "Adjusts the brightness to the light around you and learns from the changes you make."
            checked: Display.autoBrightness
            onToggled: Display.setAutoBrightness(checked)
        }

        FormCard.FormDelegateSeparator {}

        FormCard.FormButtonDelegate {
            icon.name: "edit-undo-symbolic"
            text: "Reset learned brightness"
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
            text: "Always use 60 Hz"
            description: "Extends battery life. Scrolling and animations look less smooth."
            checked: Display.savingRefresh
            onToggled: Display.setSavingRefresh(checked)
        }
    }

    // Means nothing while the screen is at 60 Hz all the time.
    FormCard.FormHeader {
        visible: stillCard.visible
        title: "Adaptive refresh rate"
    }

    FormCard.FormSectionText {
        visible: stillCard.visible
        text: "Saves battery by lowering the refresh rate from 120 Hz to 60 Hz while nothing on the screen moves."
    }

    FormCard.FormCard {
        id: stillCard

        visible: Display.features.stillRate && !Display.savingRefresh

        FormCard.FormRadioDelegate {
            text: "Always"
            description: "Saves the most battery. You may notice a very faint flicker when the screen is dim."
            enabled: !Display.stillRate.busy
            checked: Display.stillRate.choice === "all"
            onClicked: Display.setStillRate("all")
        }

        FormCard.FormRadioDelegate {
            text: "Only when the screen is bright"
            description: "Saves battery without a visible change."
            enabled: !Display.stillRate.busy
            checked: Display.stillRate.choice === "bright"
            onClicked: Display.setStillRate("bright")
        }

        FormCard.FormRadioDelegate {
            text: "Off"
            description: "The screen always runs at 120 Hz."
            enabled: !Display.stillRate.busy
            checked: Display.stillRate.choice === "off"
            onClicked: Display.setStillRate("off")
        }
    }

    FormCard.FormHeader {
        visible: Display.features.displayColour
        title: "Screen mode"
    }

    FormCard.FormCard {
        visible: Display.features.displayColour

        FormCard.FormRadioDelegate {
            text: "Vivid"
            description: "Rich, vibrant colours."
            checked: !Display.naturalColours
            onClicked: Display.setNaturalColours(false)
        }

        FormCard.FormRadioDelegate {
            text: "Natural"
            description: "Accurate, true-to-life colours."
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
