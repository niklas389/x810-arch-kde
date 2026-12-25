// SPDX-License-Identifier: MIT
// A question before something that is hard to take back: Cancel, and one
// button that says what will happen.

import QtQuick
import org.kde.kirigami as Kirigami
import GalaxyCompanion

Kirigami.PromptDialog {
    id: dialog

    property string confirmText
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
            text: App.tr("Cancel")
            icon.name: "dialog-cancel"
            onTriggered: dialog.close()
        },
        Kirigami.Action {
            text: dialog.confirmText
            icon.name: dialog.destructive ? "dialog-warning" : "dialog-ok"
            onTriggered: {
                dialog.answeredYes = true;
                dialog.close();
            }
        }
    ]
}
