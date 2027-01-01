// SPDX-License-Identifier: MIT
// A row that says how one thing stands and opens the page about it.

import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard

FormCard.FormButtonDelegate {
    id: delegate

    required property string page
    property string value

    onClicked: applicationWindow().showPage(page)
    Accessible.description: value
    // The arrow goes after the value, not before it.
    trailingLogo.visible: false

    trailing: RowLayout {
        spacing: Kirigami.Units.smallSpacing

        QQC2.Label {
            Layout.maximumWidth: delegate.width * 0.4
            text: delegate.value
            color: Kirigami.Theme.disabledTextColor
            elide: Text.ElideRight
        }

        FormCard.FormArrow {
            direction: Qt.RightArrow
        }
    }
}
