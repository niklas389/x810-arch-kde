// SPDX-License-Identifier: MIT
// Encryption: how the tablet's encryption stands, and the requests that the
// next start acts on.
//
// No PIN, passphrase or recovery key is typed or shown here; why, is in
// encryption_bridge.py.  The one text field of the page takes the
// partition's name, as the yes to encrypting (tests/test_encryption.py).

pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard
import GalaxyCompanion

FormCard.FormCardPage {
    id: page

    readonly property var status: Encryption.state
    readonly property bool asked: status.encryptAsked || status.pinAsked

    // The state is only read again while the page is on screen.
    onVisibleChanged: Encryption.active = visible
    Component.onCompleted: Encryption.active = visible
    Component.onDestruction: Encryption.active = false

    Connections {
        target: Encryption

        function onAsked() {
            restartQuestion.open();
        }
    }

    Kirigami.InlineMessage {
        Layout.fillWidth: true
        Layout.margins: Kirigami.Units.largeSpacing
        visible: page.status.error.length > 0
        type: Kirigami.MessageType.Warning
        text: "How the encryption stands could not be read: " + page.status.error
    }

    Kirigami.InlineMessage {
        Layout.fillWidth: true
        Layout.margins: Kirigami.Units.largeSpacing
        visible: page.status.recoveryMissing
        type: Kirigami.MessageType.Error
        text: "There is no recovery key. If the PIN or passphrase is lost, or the secure element "
            + "fails, nothing opens this tablet any more. Make a recovery key now, with the "
            + "command under “In a terminal”, and keep it away from the tablet."
    }

    Kirigami.InlineMessage {
        Layout.fillWidth: true
        Layout.margins: Kirigami.Units.largeSpacing
        visible: page.asked
        type: Kirigami.MessageType.Information
        text: page.status.encryptAsked
            ? "At the next start the tablet asks for a new passphrase on its own keyboard, twice, and then encrypts itself."
            : "At the next start the tablet is opened as usual. Then it asks for the new PIN on its own keyboard, twice. Have the recovery key at hand."
    }

    FormCard.FormCard {
        visible: page.asked

        FormCard.FormButtonDelegate {
            icon.name: "system-reboot-symbolic"
            text: "Restart now"
            description: "Plasma asks once more."
            onClicked: Encryption.restart()
        }

        FormCard.FormDelegateSeparator {}

        FormCard.FormButtonDelegate {
            enabled: !Encryption.busy
            icon.name: "edit-undo-symbolic"
            text: "Take the request back"
            description: "The next start then asks for nothing new."
            onClicked: Encryption.cancelRequests()
        }
    }

    FormCard.FormHeader {
        visible: page.status.loaded
        title: "State"
    }

    FormCard.FormCard {
        visible: page.status.loaded

        Repeater {
            model: page.status.rows

            ValueDelegate {
                required property var modelData

                text: modelData.title
                value: modelData.value
            }
        }
    }

    FormCard.FormHeader {
        visible: page.status.canAskEncrypt
        title: "Encrypt"
    }

    FormCard.FormSectionText {
        visible: page.status.canAskEncrypt
        text: "Protects your files when the tablet is lost or stolen while it is switched off. "
            + "Every start then asks for a passphrase, or for a PIN once one is set."
    }

    Kirigami.InlineMessage {
        Layout.fillWidth: true
        Layout.margins: Kirigami.Units.largeSpacing
        visible: page.status.canAskEncrypt && page.status.encryptProblem.length > 0
        type: Kirigami.MessageType.Warning
        text: "The last try to encrypt did not finish: " + page.status.encryptProblem
    }

    FormCard.FormCard {
        visible: page.status.canAskEncrypt

        FormCard.FormButtonDelegate {
            enabled: !Encryption.busy
            icon.name: "drive-harddisk-encrypted-symbolic"
            text: "Encrypt this tablet"
            description: "At the next start. Takes about 17 minutes."
            onClicked: encryptQuestion.open()
        }
    }

    FormCard.FormHeader {
        visible: page.status.encrypted
        title: "Boot PIN"
    }

    FormCard.FormSectionText {
        visible: page.status.encrypted
        text: "The PIN is never typed here. It is asked for on the tablet's own keyboard while it starts, before "
            + "any other program runs that could read along. That is safer, and it is why "
            + "every change of the PIN needs a restart."
    }

    Kirigami.InlineMessage {
        Layout.fillWidth: true
        Layout.margins: Kirigami.Units.largeSpacing
        visible: page.status.encrypted && page.status.pinProblem.length > 0
        type: Kirigami.MessageType.Warning
        text: page.status.pinProblem
    }

    FormCard.FormCard {
        visible: page.status.encrypted

        FormCard.FormButtonDelegate {
            enabled: page.status.canAskPin && !Encryption.busy
            icon.name: "lock-symbolic"
            text: page.status.pinSet ? "Change the boot PIN" : "Set a boot PIN"
            description: page.status.pinNote || "At the next start. Have the recovery key at hand."
            onClicked: pinQuestion.open()
        }
    }

    FormCard.FormHeader {
        visible: page.status.loaded
        title: "In a terminal"
    }

    FormCard.FormSectionText {
        visible: page.status.encrypted
        text: "These need a key typed, or write one down. That does not belong in a window, so "
            + "they are commands."
    }

    FormCard.FormCard {
        visible: page.status.loaded

        Repeater {
            model: page.status.commands

            FormCard.AbstractFormDelegate {
                id: commandRow

                required property var modelData

                background: null
                text: modelData.title

                contentItem: ColumnLayout {
                    spacing: Kirigami.Units.smallSpacing

                    QQC2.Label {
                        Layout.fillWidth: true
                        text: commandRow.modelData.title
                        wrapMode: Text.Wrap
                    }

                    QQC2.Label {
                        Layout.fillWidth: true
                        text: commandRow.modelData.text
                        color: Kirigami.Theme.disabledTextColor
                        wrapMode: Text.Wrap
                    }

                    CommandText {
                        Layout.fillWidth: true
                        command: commandRow.modelData.command
                    }
                }
            }
        }
    }

    FormCard.FormHeader {
        visible: page.status.encrypted
        title: "Good to know"
    }

    FormCard.FormCard {
        visible: page.status.encrypted

        FormCard.FormTextDelegate {
            icon.name: "clock-symbolic"
            text: "After wrong PINs"
            description: "After several wrong PINs in a row the secure element makes you wait: seconds first, then "
                + "minutes, longer each time. The wait only runs down while the tablet stays on "
                + "at the prompt; a restart starts it over. The recovery key opens the tablet at "
                + "any time."
        }

        FormCard.FormDelegateSeparator {}

        FormCard.FormTextDelegate {
            icon.name: "drive-removable-media-symbolic"
            text: "What to keep away from the tablet"
            description: "The recovery key and the copy of the header. Left on the tablet they "
                + "are locked in when they are needed; lying beside it they are a way in for "
                + "whoever finds them."
        }
    }

    ConfirmDialog {
        id: encryptQuestion

        maximumWidth: Kirigami.Units.gridUnit * 30
        title: "Encrypt this tablet?"
        subtitle: "At the next start the tablet asks for a new passphrase on its own keyboard, twice, "
            + "and then encrypts everything on it in place. An empty answer leaves it as it is.\n\n"
            + "On this tablet that took about 17 minutes for 223 GiB. It needs the battery at "
            + "40 %, or at 15 % with the charger connected; connected is best. Do not switch it "
            + "off meanwhile; if it stops all the same, it goes on at the next start.\n\n"
            + "Right after that make a recovery key, then set a boot PIN; both are on this page. "
            + "Until then only the passphrase opens the tablet.\n\n"
            + "Copy what matters to you somewhere else first.\n\n"
            + "To ask for it, type the name of the partition: " + page.status.partition
        confirmText: "Encrypt at the next start"
        confirmEnabled: partitionName.text === page.status.partition
        destructive: true
        onAboutToShow: partitionName.clear()
        onConfirmed: Encryption.requestEncrypt(partitionName.text)

        // Not a secret: the name that gts9p-encryption wants typed as the yes.
        QQC2.TextField {
            id: partitionName

            Layout.fillWidth: true
            placeholderText: "Name of the partition"
            inputMethodHints: Qt.ImhNoAutoUppercase | Qt.ImhNoPredictiveText
        }
    }

    ConfirmDialog {
        id: pinQuestion

        maximumWidth: Kirigami.Units.gridUnit * 30
        title: page.status.pinSet ? "Change the boot PIN?" : "Set a boot PIN?"
        subtitle: "This leaves a request. At the next start the tablet is opened as usual and then "
            + "asks for the new PIN on its own keyboard, twice: 6 digits or more. An empty "
            + "answer leaves everything as it is.\n\n"
            + (page.status.pinSet
                ? "Have the recovery key at hand: if the secure element does not take the new PIN, the old one is gone too."
                : "Have the recovery key at hand: it opens the tablet if something goes wrong with the PIN.")
        confirmText: "Ask at the next start"
        onConfirmed: Encryption.requestPin()
    }

    ConfirmDialog {
        id: restartQuestion

        maximumWidth: Kirigami.Units.gridUnit * 30
        title: "Restart now?"
        subtitle: "The request is left. The tablet acts on it at the next start, now or whenever "
            + "you restart it; until then you can take it back on this page. After that start "
            + "this page shows how it went."
        confirmText: "Restart now"
        cancelText: "Later"
        onConfirmed: Encryption.restart()
    }
}
