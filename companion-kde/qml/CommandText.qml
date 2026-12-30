// SPDX-License-Identifier: MIT
// A command to run in a terminal: text that can be selected, and a button
// that copies it.  It is shown, never run.

import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

RowLayout {
    id: row

    required property string command

    spacing: Kirigami.Units.smallSpacing

    QQC2.TextArea {
        id: commandText

        Layout.fillWidth: true
        readOnly: true
        text: row.command
        textFormat: TextEdit.PlainText
        font.family: "monospace"
        wrapMode: TextEdit.Wrap
        Accessible.name: "Command"
    }

    QQC2.ToolButton {
        icon.name: "edit-copy-symbolic"
        text: "Copy the command"
        display: QQC2.AbstractButton.IconOnly
        onClicked: {
            commandText.selectAll();
            commandText.copy();
            commandText.deselect();
            applicationWindow().showPassiveNotification("Command copied");
        }

        QQC2.ToolTip.text: text
        QQC2.ToolTip.visible: hovered
        QQC2.ToolTip.delay: Kirigami.Units.toolTipDelay
    }
}
