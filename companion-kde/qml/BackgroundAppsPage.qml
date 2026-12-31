// SPDX-License-Identifier: MIT
// Background apps: which applications stand still while the screen is off.

pragma ComponentBehavior: Bound

import QtQuick
import org.kde.kirigamiaddons.formcard as FormCard
import GalaxyCompanion

FormCard.FormCardPage {
    onVisibleChanged: BackgroundApps.active = visible
    Component.onCompleted: BackgroundApps.active = visible
    Component.onDestruction: BackgroundApps.active = false

    FormCard.FormHeader {
        title: "While the screen is off"
    }

    FormCard.FormCard {
        FormCard.FormSwitchDelegate {
            icon.name: "media-playback-pause-symbolic"
            text: "Pause chosen apps"
            description: "They stand still from half a minute after the screen went off, "
                + "which saves battery, and go on when it is on again."
            checked: BackgroundApps.enabled
            onToggled: BackgroundApps.setEnabled(checked)
        }
    }

    FormCard.FormHeader {
        title: "Apps"
    }

    FormCard.FormSectionText {
        text: "A paused app gets no messages and shows no notifications. "
            + "An app is left alone while it plays or records sound, sends, receives or saves a lot, "
            + "works hard, or runs a Steam game. Do not choose an alarm clock."
    }

    FormCard.FormCard {
        Repeater {
            model: BackgroundApps.apps

            FormCard.FormSwitchDelegate {
                required property var modelData

                icon.name: modelData.icon
                text: modelData.name
                description: modelData.running ? "" : "Not running"
                enabled: BackgroundApps.enabled
                checked: modelData.chosen
                onToggled: BackgroundApps.choose(modelData.id, checked)
            }
        }

        FormCard.FormTextDelegate {
            visible: BackgroundApps.apps.length === 0
            text: "No app has been open yet"
        }
    }

    FormCard.FormSectionText {
        text: "An app is listed once it has been open, and stays here."
    }
}
