// SPDX-License-Identifier: MIT
// Developer: USB and wireless debugging over adb, and the sleep mode.  Each
// switch asks once before it is turned on.

import QtQuick
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard
import GalaxyCompanion

FormCard.FormCardPage {
    id: page

    function applyDebugging() {
        Developer.setDebugging(usb.checked, wireless.checked);
    }

    onVisibleChanged: Developer.active = visible
    Component.onCompleted: Developer.active = visible
    Component.onDestruction: Developer.active = false

    FormCard.FormHeader {
        visible: Developer.features.debugging
        title: App.tr("Debugging")
    }

    FormCard.FormSectionText {
        visible: Developer.features.debugging
        text: App.tr("A computer with adb can open a shell, copy files and install software as you. Each computer has to be allowed on this screen first.")
    }

    FormCard.FormCard {
        visible: Developer.features.debugging

        FormCard.FormSwitchDelegate {
            id: usb

            enabled: Developer.features.usbSupported && !Developer.busy
            icon.name: "drive-removable-media-symbolic"
            text: App.tr("USB debugging")
            description: App.tr("Debug mode when USB is connected")
            checked: Developer.state.usb
            onToggled: checked ? usbQuestion.open() : page.applyDebugging()
        }

        FormCard.FormButtonDelegate {
            enabled: !Developer.busy
            text: App.tr("Revoke USB debugging authorisations")
            description: Developer.state.approved
            onClicked: revokeQuestion.open()
        }

        FormCard.FormSwitchDelegate {
            id: wireless

            enabled: !Developer.busy
            icon.name: "network-wireless-symbolic"
            text: App.tr("Wireless debugging")
            description: App.tr("Debug mode when Wi-Fi is connected")
            checked: Developer.state.wireless
            onToggled: checked ? wirelessQuestion.open() : page.applyDebugging()
        }

        ValueDelegate {
            visible: Developer.state.wireless
            text: App.tr("IP address & port")
            value: Developer.state.addresses
        }

        ValueDelegate {
            text: App.tr("adb daemon")
            value: Developer.state.daemon
        }
    }

    FormCard.FormHeader {
        visible: Developer.features.sleep
        title: App.tr("Sleep")
    }

    FormCard.FormSectionText {
        visible: Developer.features.sleep
        text: App.tr("This tablet uses light sleep. Deep sleep saves no more battery here and has failed to wake, so it is for debugging only.")
    }

    FormCard.FormCard {
        visible: Developer.features.sleep

        FormCard.FormSwitchDelegate {
            enabled: !Developer.busy
            icon.name: "weather-clear-night-symbolic"
            text: App.tr("Deep sleep")
            description: App.tr("Use deep sleep instead of light sleep")
            checked: Developer.state.deepSleep
            onToggled: checked ? deepSleepQuestion.open() : Developer.setDeepSleep(false)
        }

        ValueDelegate {
            text: App.tr("Sleep mode in use")
            value: Developer.state.sleepInUse
        }
    }

    // Answered no, the switch goes back to what is in effect.
    ConfirmDialog {
        id: usbQuestion

        title: App.tr("Allow USB debugging?")
        subtitle: App.tr("USB debugging is intended for development purposes only. Use it to copy data between your computer and your device, install apps on your device without notification, and read log data.")
        confirmText: App.tr("OK")
        onConfirmed: page.applyDebugging()
        onCancelled: Developer.refresh()
    }

    ConfirmDialog {
        id: wirelessQuestion

        title: App.tr("Allow wireless debugging?")
        subtitle: Developer.features.wirelessBody
        confirmText: App.tr("OK")
        onConfirmed: page.applyDebugging()
        onCancelled: Developer.refresh()
    }

    ConfirmDialog {
        id: revokeQuestion

        title: App.tr("Revoke access to USB debugging from all computers you've previously authorised?")
        confirmText: App.tr("OK")
        destructive: true
        onConfirmed: Developer.revoke()
    }

    ConfirmDialog {
        id: deepSleepQuestion

        title: App.tr("Use deep sleep?")
        subtitle: App.tr("Deep sleep is intended for debugging only. On this tablet it saves no battery over light sleep, and it has failed to wake: the tablet then looks switched off until it is forced to restart, and unsaved work is lost.")
        confirmText: App.tr("OK")
        destructive: true
        onConfirmed: Developer.setDeepSleep(true)
        onCancelled: Developer.refresh()
    }
}
