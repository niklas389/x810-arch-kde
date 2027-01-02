// SPDX-License-Identifier: MIT
// Encryption: how the tablet's encryption stands, and the requests that the
// next start acts on; what the check at the start found, and when a locked
// tablet switches off.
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
    readonly property var bootCheck: Encryption.bootCheck
    readonly property bool asked: status.encryptAsked || status.pinAsked

    // The state is only read again while the page is on screen.
    onVisibleChanged: Encryption.active = visible
    Component.onCompleted: Encryption.active = visible
    Component.onDestruction: if (visible) Encryption.active = false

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
        text: "Couldn't read the encryption status: " + page.status.error
    }

    Kirigami.InlineMessage {
        Layout.fillWidth: true
        Layout.margins: Kirigami.Units.largeSpacing
        visible: page.bootCheck.changed.length > 0
        type: Kirigami.MessageType.Error
        text: "The tablet has been changed: " + page.bootCheck.changed + ". If this wasn't you, "
            + "someone may have tampered with it. Don't enter your PIN or recovery key at startup "
            + "until the system software has been reinstalled."
    }

    Kirigami.InlineMessage {
        Layout.fillWidth: true
        Layout.margins: Kirigami.Units.largeSpacing
        visible: page.status.unprotected
        type: Kirigami.MessageType.Warning
        text: "Your data isn't encrypted. Anyone who gets hold of this tablet can read what's on it, "
            + "even without signing in."
    }

    Kirigami.InlineMessage {
        Layout.fillWidth: true
        Layout.margins: Kirigami.Units.largeSpacing
        visible: page.status.recoveryMissing
        type: Kirigami.MessageType.Error
        text: "No recovery key is set up. If you forget your PIN or passphrase, or the secure "
            + "element fails, your data can't be recovered. Create a recovery key now, using the "
            + "command under “Advanced”, and store it somewhere other than this tablet."
    }

    Kirigami.InlineMessage {
        Layout.fillWidth: true
        Layout.margins: Kirigami.Units.largeSpacing
        visible: page.asked
        type: Kirigami.MessageType.Information
        text: page.status.encryptAsked
            ? "Encryption is scheduled. At the next restart you'll choose a passphrase on the startup screen, and the tablet will then encrypt itself."
            : "A PIN change is scheduled. At the next restart, unlock the tablet as usual, then enter the new PIN twice on the startup screen. Keep your recovery key at hand."
    }

    FormCard.FormCard {
        visible: page.asked

        FormCard.FormButtonDelegate {
            icon.name: "system-reboot-symbolic"
            text: "Restart now"
            description: "You'll be asked to confirm."
            onClicked: Encryption.restart()
        }

        FormCard.FormDelegateSeparator {}

        FormCard.FormButtonDelegate {
            enabled: !Encryption.busy
            icon.name: "edit-undo-symbolic"
            text: "Cancel request"
            description: "Nothing will change at the next restart."
            onClicked: Encryption.cancelRequests()
        }
    }

    FormCard.FormHeader {
        visible: page.status.loaded
        title: "Status"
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
        title: "Device encryption"
    }

    FormCard.FormSectionText {
        visible: page.status.canAskEncrypt
        text: "Protects your data if the tablet is lost or stolen while it's switched off. "
            + "Once it's on, every start asks for your passphrase, or for your PIN after you set one up."
    }

    Kirigami.InlineMessage {
        Layout.fillWidth: true
        Layout.margins: Kirigami.Units.largeSpacing
        visible: page.status.canAskEncrypt && page.status.encryptProblem.length > 0
        type: Kirigami.MessageType.Warning
        text: "The last encryption attempt didn't finish: " + page.status.encryptProblem
    }

    FormCard.FormCard {
        visible: page.status.canAskEncrypt

        FormCard.FormButtonDelegate {
            enabled: !Encryption.busy
            icon.name: "drive-harddisk-encrypted-symbolic"
            text: "Turn on encryption"
            description: "Starts at the next restart and takes about 20 minutes."
            onClicked: encryptQuestion.open()
        }

        FormCard.FormDelegateSeparator {}

        FormCard.FormSwitchDelegate {
            text: "Remind me at login"
            description: "Shows a notification while encryption is off."
            checked: Encryption.reminder
            onToggled: Encryption.setReminder(checked)
        }
    }

    FormCard.FormHeader {
        visible: page.status.encrypted
        title: "Boot PIN"
    }

    FormCard.FormSectionText {
        visible: page.status.encrypted
        text: "For your security, the PIN is never entered in this app. You enter it on the startup screen, before "
            + "any other software is running. That's why changing the PIN requires "
            + "a restart."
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
            text: page.status.pinSet ? "Change boot PIN" : "Set up boot PIN"
            description: page.status.pinNote || "Takes effect at the next restart. Keep your recovery key at hand."
            onClicked: pinQuestion.open()
        }
    }

    FormCard.FormHeader {
        visible: page.status.canSwitchOff
        title: "Automatic switch-off"
    }

    FormCard.FormSectionText {
        visible: page.status.canSwitchOff
        text: "While the tablet is on or asleep, the key to your data stays in its memory. "
            + "Switching off removes it. Open apps are closed, and unsaved work is lost."
    }

    Kirigami.InlineMessage {
        Layout.fillWidth: true
        Layout.margins: Kirigami.Units.largeSpacing
        visible: page.status.switchOffDamaged
        type: Kirigami.MessageType.Warning
        text: "The saved setting can't be read, so the tablet doesn't switch off by itself. Choose it again."
    }

    FormCard.FormCard {
        visible: page.status.canSwitchOff

        FormCard.FormComboBoxDelegate {
            enabled: !Encryption.busy
            text: "Switch off when locked"
            description: "Counts the time that the tablet is locked, awake or asleep. Unlocking starts it over."
            model: Encryption.switchOffChoices
            currentIndex: page.status.switchOffIndex
            onActivated: index => Encryption.setSwitchOff(index)
        }
    }

    FormCard.FormHeader {
        visible: page.bootCheck.shown
        title: "Startup check"
    }

    FormCard.FormSectionText {
        visible: page.bootCheck.shown
        text: "Each time the tablet starts, it checks whether its startup software, recovery system "
            + "and encryption keys were changed. This finds simple tampering only: someone who "
            + "replaces the startup software can also fool this check."
    }

    Kirigami.InlineMessage {
        Layout.fillWidth: true
        Layout.margins: Kirigami.Units.largeSpacing
        visible: page.bootCheck.problem.length > 0
        type: Kirigami.MessageType.Warning
        text: page.bootCheck.problem
    }

    FormCard.FormCard {
        visible: page.bootCheck.shown

        ValueDelegate {
            text: "Result"
            value: page.bootCheck.summary
        }

        Repeater {
            model: page.bootCheck.rows

            ValueDelegate {
                required property var modelData

                text: modelData.title
                value: modelData.value
            }
        }

        FormCard.FormTextDelegate {
            visible: page.bootCheck.softwareChanged
            icon.name: "dialog-warning"
            text: "The startup software isn't the installed version"
            description: "This can happen when a system update was interrupted. Reinstall the "
                + "package linux-gts9p, then restart."
        }

        FormCard.FormButtonDelegate {
            visible: page.bootCheck.canConfirm
            enabled: !Encryption.busy
            icon.name: "dialog-ok-symbolic"
            text: page.bootCheck.ownChange ? "I made this change" : "Save the current state"
            description: page.bootCheck.ownChange
                ? "Confirms the change, so that it's no longer reported."
                : "The state saved for comparison is damaged. Later checks compare with the current one."
            onClicked: changesQuestion.open()
        }
    }

    FormCard.FormHeader {
        visible: page.status.loaded
        title: "Advanced"
    }

    FormCard.FormSectionText {
        visible: page.status.encrypted
        text: "These actions ask for a key or display one, so they run in a terminal "
            + "instead of this app."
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
            text: "Too many wrong attempts"
            description: "After several wrong PINs in a row, the secure element enforces a waiting period that grows with each attempt: seconds at first, "
                + "then minutes and longer. The wait only counts down while the tablet stays on "
                + "at the startup screen; restarting starts it over. The recovery key unlocks the tablet at "
                + "any time."
        }

        FormCard.FormDelegateSeparator {}

        FormCard.FormTextDelegate {
            icon.name: "drive-removable-media-symbolic"
            text: "Store separately from the tablet"
            description: "Your recovery key and the header backup. Stored on the tablet, they're "
                + "locked away when you need them; kept next to it, they give access to "
                + "anyone who finds them."
        }
    }

    ConfirmDialog {
        id: encryptQuestion

        maximumWidth: Kirigami.Units.gridUnit * 30
        title: "Turn on device encryption?"
        subtitle: "At the next restart you'll choose a passphrase on the startup screen, and the tablet "
            + "will then encrypt all of its storage in place. Leave the passphrase empty to cancel.\n\n"
            + "Encryption takes about 20 minutes. The battery must be at 40 % or more, or at "
            + "15 % with the charger connected; keeping it connected is recommended. Don't switch "
            + "the tablet off while it's encrypting. If it's interrupted, encryption continues at the next start.\n\n"
            + "Afterwards, create a recovery key and set up a boot PIN on this page. "
            + "Until then, only the passphrase unlocks the tablet.\n\n"
            + "Back up important data before you continue.\n\n"
            + "To confirm, type the partition name: " + page.status.partition
        confirmText: "Encrypt at next restart"
        confirmEnabled: partitionName.text === page.status.partition
        destructive: true
        onAboutToShow: partitionName.clear()
        onConfirmed: Encryption.requestEncrypt(partitionName.text)

        // Not a secret: the name that gts9p-encryption wants typed as the yes.
        QQC2.TextField {
            id: partitionName

            Layout.fillWidth: true
            placeholderText: "Partition name"
            inputMethodHints: Qt.ImhNoAutoUppercase | Qt.ImhNoPredictiveText
        }
    }

    ConfirmDialog {
        id: pinQuestion

        maximumWidth: Kirigami.Units.gridUnit * 30
        title: page.status.pinSet ? "Change boot PIN?" : "Set up boot PIN?"
        subtitle: "At the next restart, unlock the tablet as usual. You'll then be asked to enter the new PIN "
            + "twice on the startup screen. Use at least 6 digits; 8 or more are recommended. Leave it "
            + "empty to keep things as they are.\n\n"
            + (page.status.pinSet
                ? "Keep your recovery key at hand: if the new PIN can't be saved, the current PIN stops working too."
                : "Keep your recovery key at hand: it unlocks the tablet if something goes wrong.")
        confirmText: "Schedule for next restart"
        onConfirmed: Encryption.requestPin()
    }

    ConfirmDialog {
        id: changesQuestion

        maximumWidth: Kirigami.Units.gridUnit * 30
        title: page.bootCheck.ownChange ? "Did you make this change?" : "Save the current state?"
        subtitle: "Confirm only if you know the reason, for example a new recovery system, a new "
            + "recovery key or a changed passphrase. Later checks compare with the current state."
        confirmText: "Confirm"
        destructive: true
        onConfirmed: Encryption.confirmChanges()
    }

    ConfirmDialog {
        id: restartQuestion

        maximumWidth: Kirigami.Units.gridUnit * 30
        title: "Restart now?"
        subtitle: "Your request is saved and takes effect at the next restart, whether now or "
            + "later. Until then, you can cancel it on this page. After the restart, "
            + "this page shows the result."
        confirmText: "Restart now"
        cancelText: "Later"
        onConfirmed: Encryption.restart()
    }
}
