// SPDX-License-Identifier: MIT
// A question before something that is hard to take back: Cancel, and one
// button that says what will happen.

import QtQuick
import org.kde.kirigami as Kirigami
import GalaxyCompanion

Kirigami.PromptDialog {
    id: dialog

    property string confirmText
    property string cancelText: App.tr("Cancel")
    // False while something in the dialog is still to be filled in.
    property bool confirmEnabled: true
    property bool destructive: false
    property bool answeredYes: false

    signal confirmed()
    // Closed any other way: Cancel, Escape, a tap beside it.
    signal cancelled()

    standardButtons: Kirigami.Dialog.NoButton
    showCloseButton: false
    dialogType: destructive ? Kirigami.PromptDialog.Warning : Kirigami.PromptDialog.None

    onOpened: answeredYes = false
    onClosed: {
        if (answeredYes) {
            confirmed();
        } else {
            cancelled();
        }
    }

    customFooterActions: [
        Kirigami.Action {
            text: dialog.cancelText
            icon.name: "dialog-cancel"
            onTriggered: dialog.close()
        },
        Kirigami.Action {
            enabled: dialog.confirmEnabled
            text: dialog.confirmText
            icon.name: dialog.destructive ? "dialog-warning" : "dialog-ok"
            onTriggered: {
                dialog.answeredYes = true;
                dialog.close();
            }
        }
    ]
}
