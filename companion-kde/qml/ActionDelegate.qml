// SPDX-License-Identifier: MIT
// A row for something that can be given an action: a hardware button, a
// cover key, an S Pen gesture.  It shows the chosen action and opens the
// chooser.

import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard
import GalaxyCompanion

FormCard.FormButtonDelegate {
    id: delegate

    // The settings key that holds the action.
    required property string setting
    required property ActionChooser chooser
    readonly property var shown: Actions.shown[setting]

    onClicked: chooser.choose(setting, text)
    Accessible.description: App.tr("Choose action")
    // The arrow goes after the chosen action, not before it.
    trailingLogo.visible: false

    trailing: RowLayout {
        spacing: Kirigami.Units.smallSpacing

        Kirigami.Icon {
            Layout.preferredWidth: Kirigami.Units.iconSizes.small
            Layout.preferredHeight: Kirigami.Units.iconSizes.small
            source: delegate.shown.icon
        }

        QQC2.Label {
            Layout.maximumWidth: delegate.width * 0.4
            text: delegate.shown.label
            color: Kirigami.Theme.disabledTextColor
            elide: Text.ElideRight
        }

        FormCard.FormArrow {
            direction: Qt.RightArrow
        }
    }
}
