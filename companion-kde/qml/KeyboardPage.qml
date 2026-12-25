// SPDX-License-Identifier: MIT
// Cover keyboard: the cover that is or was connected, and what its special
// keys do.

pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard
import GalaxyCompanion

FormCard.FormCardPage {
    id: page

    readonly property var cover: CoverKeyboard.cover

    ServiceMessage {
        consequence: "A cover is not recognised and its special keys keep their own actions until it runs."
    }

    ColumnLayout {
        Layout.fillWidth: true
        Layout.margins: Kirigami.Units.gridUnit * 2
        visible: !page.cover.known
        spacing: Kirigami.Units.largeSpacing

        Kirigami.Icon {
            Layout.alignment: Qt.AlignHCenter
            Layout.preferredWidth: Kirigami.Units.iconSizes.huge
            Layout.preferredHeight: Kirigami.Units.iconSizes.huge
            source: "input-keyboard-symbolic"
        }

        Kirigami.Heading {
            Layout.fillWidth: true
            text: App.tr("Connect a compatible keyboard cover to continue")
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.Wrap
        }

        QQC2.Label {
            Layout.fillWidth: true
            text: App.tr("Galaxy Companion will remember it, so you can configure it later even when it is disconnected.")
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.Wrap
        }

        QQC2.Button {
            Layout.alignment: Qt.AlignHCenter
            icon.name: "view-list-details-symbolic"
            text: App.tr("Compatible keyboards")
            onClicked: coversDialog.open()
        }
    }

    FormCard.FormHeader {
        visible: page.cover.known
        title: App.tr("Cover keyboard")
        actions: Kirigami.Action {
            icon.name: "view-list-details-symbolic"
            text: App.tr("Compatible keyboards")
            onTriggered: coversDialog.open()
        }
    }

    FormCard.FormCard {
        visible: page.cover.known

        FormCard.FormTextDelegate {
            icon.name: "input-keyboard-symbolic"
            text: page.cover.name
            description: page.cover.detail

            trailing: QQC2.ToolButton {
                visible: !page.cover.connected
                icon.name: "window-close-symbolic"
                text: App.tr("Forget this keyboard")
                display: QQC2.AbstractButton.IconOnly
                onClicked: forgetQuestion.open()

                QQC2.ToolTip.text: text
                QQC2.ToolTip.visible: hovered
                QQC2.ToolTip.delay: Kirigami.Units.toolTipDelay
            }
        }
    }

    FormCard.FormHeader {
        visible: page.cover.known
        title: App.tr("Special keys")
        actions: Kirigami.Action {
            icon.name: "edit-undo-symbolic"
            text: App.tr("Restore defaults")
            onTriggered: restoreQuestion.open()
        }
    }

    FormCard.FormSectionText {
        visible: page.cover.known
        text: App.tr("Choose what each dedicated or Fn shortcut should do.")
    }

    FormCard.FormCard {
        visible: page.cover.known

        Repeater {
            model: CoverKeyboard.features.keys

            ActionDelegate {
                required property var modelData

                // The Galaxy AI key only on a cover that has one.
                visible: !modelData.aiKey || page.cover.aiKey
                setting: modelData.setting
                chooser: actionChooser
                text: modelData.title
                description: modelData.subtitle
            }
        }
    }

    ActionChooser {
        id: actionChooser
    }

    Kirigami.Dialog {
        id: coversDialog

        title: App.tr("Compatible keyboards")
        padding: 0
        preferredWidth: Kirigami.Units.gridUnit * 28

        ColumnLayout {
            spacing: 0

            Kirigami.TitleSubtitle {
                Layout.fillWidth: true
                Layout.margins: Kirigami.Units.largeSpacing
                title: App.tr("Samsung keyboard covers")
                subtitle: CoverKeyboard.features.coversDescription
                wrapMode: Text.Wrap
            }

            Repeater {
                model: CoverKeyboard.features.covers

                Kirigami.IconTitleSubtitle {
                    required property var modelData

                    Layout.fillWidth: true
                    Layout.margins: Kirigami.Units.largeSpacing
                    icon.name: "input-keyboard-symbolic"
                    title: modelData.title
                    subtitle: modelData.subtitle
                    wrapMode: Text.Wrap
                }
            }
        }
    }

    ConfirmDialog {
        id: forgetQuestion

        title: App.tr("Forget this keyboard?")
        subtitle: App.tr("It will appear again automatically the next time you connect it.")
        confirmText: App.tr("Forget")
        destructive: true
        onConfirmed: CoverKeyboard.forget()
    }

    ConfirmDialog {
        id: restoreQuestion

        title: App.tr("Restore all keyboard mappings?")
        subtitle: App.tr("Every special key will return to its original action.")
        confirmText: App.tr("Restore")
        destructive: true
        onConfirmed: CoverKeyboard.restoreDefaults()
    }
}
