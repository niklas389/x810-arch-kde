// SPDX-License-Identifier: MIT
// Home: which device this is.

import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard
import GalaxyCompanion

FormCard.FormCardPage {
    ColumnLayout {
        Layout.fillWidth: true
        Layout.topMargin: Kirigami.Units.gridUnit
        spacing: Kirigami.Units.smallSpacing

        Kirigami.Icon {
            Layout.alignment: Qt.AlignHCenter
            Layout.preferredWidth: Kirigami.Units.iconSizes.enormous * 1.25
            Layout.preferredHeight: Layout.preferredWidth
            Layout.bottomMargin: Kirigami.Units.largeSpacing
            source: Home.device.icon
            Accessible.name: Home.device.kind
        }

        Kirigami.Heading {
            Layout.fillWidth: true
            Layout.leftMargin: Kirigami.Units.gridUnit
            Layout.rightMargin: Kirigami.Units.gridUnit
            text: Home.device.name
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.Wrap
        }

        QQC2.Label {
            Layout.fillWidth: true
            visible: text.length > 0
            text: Home.device.model
            color: Kirigami.Theme.disabledTextColor
            horizontalAlignment: Text.AlignHCenter
        }
    }

    FormCard.FormCard {
        Layout.topMargin: Kirigami.Units.gridUnit

        Repeater {
            model: Home.rows

            ValueDelegate {
                required property var modelData

                text: modelData.title
                value: modelData.value
            }
        }
    }

    FormCard.FormSectionText {
        visible: text.length > 0
        text: Home.emptyNote
    }
}
