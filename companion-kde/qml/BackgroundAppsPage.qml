// SPDX-License-Identifier: MIT
// Background apps: which applications stand still while the screen is off.

pragma ComponentBehavior: Bound

import QtQuick
import org.kde.kirigamiaddons.formcard as FormCard
import GalaxyCompanion

FormCard.FormCardPage {
    onVisibleChanged: BackgroundApps.active = visible
    Component.onCompleted: BackgroundApps.active = visible
    Component.onDestruction: if (visible) BackgroundApps.active = false

    FormCard.FormHeader {
        title: "While the screen is off"
    }

    FormCard.FormCard {
        FormCard.FormSwitchDelegate {
            icon.name: "media-playback-pause-symbolic"
            text: "Pause selected apps"
            description: "Saves battery by pausing the apps you select shortly after the screen turns off. "
                + "They continue when you turn it back on."
            checked: BackgroundApps.enabled
            onToggled: BackgroundApps.setEnabled(checked)
        }
    }

    FormCard.FormHeader {
        title: "Apps"
    }

    FormCard.FormSectionText {
        text: "Paused apps can't receive messages, show notifications or sound alarms. "
            + "Apps that are playing or recording audio, transferring data, running a game or "
            + "otherwise busy aren't paused."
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
            text: "No apps yet"
        }
    }

    FormCard.FormSectionText {
        text: "Apps appear here after you open them for the first time."
    }
}
