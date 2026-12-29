// SPDX-License-Identifier: MIT
// Fingerprint: the fingers fprintd has for this user, and adding, testing
// and deleting them.

pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard
import GalaxyCompanion

FormCard.FormCardPage {
    id: page

    readonly property var saved: Fingerprint.saved
    readonly property var operation: Fingerprint.operation
    // While a finger is enrolled only the reader is shown, so that its
    // guidance and Cancel stay on screen in a narrow window.
    readonly property bool enrolling: operation.busy && operation.enrolling
    // Without a reader there is nothing to list, test or add.
    readonly property bool usable: saved.error.length === 0
    property string fingerToDelete
    property string fingerToName

    function toneColor(tone) {
        if (tone === "success") {
            return Kirigami.Theme.positiveTextColor;
        }
        return tone === "error" ? Kirigami.Theme.negativeTextColor : Kirigami.Theme.textColor;
    }

    onVisibleChanged: {
        if (visible) {
            Fingerprint.refresh();
        }
    }
    Component.onCompleted: Fingerprint.refresh()

    // No reader, or no fprintd: what was found instead of the list.
    Kirigami.InlineMessage {
        Layout.fillWidth: true
        Layout.margins: Kirigami.Units.largeSpacing
        visible: page.saved.error.length > 0
        type: Kirigami.MessageType.Warning
        text: page.saved.error
    }

    FormCard.FormHeader {
        visible: page.usable && !page.enrolling
        title: App.tr("Saved fingerprints")
        actions: Kirigami.Action {
            enabled: page.saved.canAdd
            icon.name: "list-add-symbolic"
            text: App.tr("Add fingerprint")
            onTriggered: Fingerprint.add()
        }
    }

    FormCard.FormSectionText {
        visible: page.usable && !page.enrolling && page.saved.loaded
        text: page.saved.description
    }

    FormCard.FormCard {
        visible: page.usable && !page.enrolling

        FormCard.FormTextDelegate {
            visible: page.saved.loaded && page.saved.prints.length === 0
            icon.name: "fingerprint-symbolic"
            text: App.tr("No fingerprints yet")
            description: App.tr("Add a finger to use fingerprint login.")
        }

        Repeater {
            model: page.saved.prints

            FormCard.FormTextDelegate {
                id: savedPrint

                required property var modelData

                icon.name: "fingerprint-symbolic"
                text: modelData.label
                description: modelData.matched ? App.tr("Fingerprint recognized") : ""

                trailing: RowLayout {
                    spacing: Kirigami.Units.smallSpacing

                    Kirigami.Icon {
                        Layout.preferredWidth: Kirigami.Units.iconSizes.small
                        Layout.preferredHeight: Kirigami.Units.iconSizes.small
                        visible: savedPrint.modelData.matched
                        source: "emblem-ok-symbolic"
                        color: Kirigami.Theme.positiveTextColor
                    }

                    QQC2.ToolButton {
                        enabled: page.saved.canDelete
                        icon.name: "document-edit-symbolic"
                        text: App.tr("Name")
                        display: QQC2.AbstractButton.IconOnly
                        onClicked: {
                            page.fingerToName = savedPrint.modelData.finger;
                            nameField.text = savedPrint.modelData.name;
                            nameField.placeholderText = savedPrint.modelData.defaultLabel;
                            nameDialog.open();
                        }

                        QQC2.ToolTip.text: text
                        QQC2.ToolTip.visible: hovered
                        QQC2.ToolTip.delay: Kirigami.Units.toolTipDelay
                    }

                    QQC2.ToolButton {
                        enabled: page.saved.canDelete
                        icon.name: "user-trash-symbolic"
                        text: App.tr("Delete {finger}").replace("{finger}", savedPrint.modelData.label)
                        display: QQC2.AbstractButton.IconOnly
                        onClicked: {
                            page.fingerToDelete = savedPrint.modelData.finger;
                            deleteQuestion.title = App.tr("Delete {finger}?")
                                .replace("{finger}", savedPrint.modelData.label);
                            deleteQuestion.open();
                        }

                        QQC2.ToolTip.text: text
                        QQC2.ToolTip.visible: hovered
                        QQC2.ToolTip.delay: Kirigami.Units.toolTipDelay
                    }
                }
            }
        }
    }

    FormCard.FormCard {
        Layout.topMargin: Kirigami.Units.largeSpacing
        visible: page.usable && !page.enrolling

        FormCard.FormTextDelegate {
            text: App.tr("Test fingerprints")

            trailing: QQC2.Button {
                enabled: page.saved.canTest
                text: App.tr("Test")
                onClicked: Fingerprint.test()
            }
        }
    }

    FormCard.FormHeader {
        visible: page.usable
        title: App.tr("Reader")
    }

    FormCard.FormCard {
        visible: page.usable

        ColumnLayout {
            Layout.fillWidth: true
            Layout.margins: Kirigami.Units.largeSpacing
            spacing: Kirigami.Units.largeSpacing

            Kirigami.Icon {
                Layout.alignment: Qt.AlignHCenter
                Layout.preferredWidth: Kirigami.Units.iconSizes.large
                Layout.preferredHeight: Kirigami.Units.iconSizes.large
                source: page.operation.icon
            }

            Kirigami.Heading {
                Layout.fillWidth: true
                level: 3
                text: page.operation.title
                color: page.toneColor(page.operation.tone)
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.Wrap
            }

            QQC2.Label {
                Layout.fillWidth: true
                visible: text.length > 0
                text: page.operation.feedback
                color: page.toneColor(page.operation.feedbackTone)
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.Wrap
            }

            QQC2.ProgressBar {
                Layout.fillWidth: true
                visible: page.operation.enrolling
                from: 0
                to: 1
                value: page.operation.fraction
            }

            QQC2.Label {
                Layout.fillWidth: true
                visible: page.operation.enrolling
                text: page.operation.progressText + " · " + page.operation.samples
                color: Kirigami.Theme.disabledTextColor
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.Wrap
            }

            QQC2.Button {
                Layout.alignment: Qt.AlignHCenter
                visible: page.operation.busy
                enabled: page.operation.cancelEnabled
                text: App.tr("Cancel")
                onClicked: Fingerprint.cancel()
            }
        }
    }

    FormCard.FormCard {
        Layout.topMargin: Kirigami.Units.largeSpacing

        FormCard.FormButtonDelegate {
            id: diagnostics

            property bool expanded: false

            text: App.tr("Diagnostics")
            description: App.tr("Results are saved even when an operation is cancelled.")
            trailingLogo.direction: expanded ? Qt.UpArrow : Qt.DownArrow
            onClicked: expanded = !expanded
        }

        QQC2.TextArea {
            Layout.fillWidth: true
            Layout.margins: Kirigami.Units.largeSpacing
            visible: diagnostics.expanded
            readOnly: true
            text: Fingerprint.log
            font.family: "monospace"
            wrapMode: TextEdit.WrapAnywhere
        }
    }

    FormCard.FormHeader {
        visible: Fingerprint.features.targetFallback
        title: App.tr("Other desktops")
    }

    FormCard.FormCard {
        visible: Fingerprint.features.targetFallback

        FormCard.FormSwitchDelegate {
            text: App.tr("Show the target on other desktops")
            description: App.tr("When the desktop has no Galaxy Companion integration of its own, a generic overlay shows where to place your finger.")
            checked: Preferences.values["fingerprint-target-fallback"]
            onToggled: Preferences.setBoolean("fingerprint-target-fallback", checked)
        }
    }

    // A name of the owner's own for a saved print.  Empty: "Fingerprint N".
    Kirigami.Dialog {
        id: nameDialog

        function save() {
            Fingerprint.rename(page.fingerToName, nameField.text);
            close();
        }

        title: App.tr("Name")
        padding: Kirigami.Units.largeSpacing
        preferredWidth: Kirigami.Units.gridUnit * 20
        standardButtons: Kirigami.Dialog.NoButton
        showCloseButton: false
        onOpened: nameField.forceActiveFocus()

        customFooterActions: [
            Kirigami.Action {
                text: App.tr("Cancel")
                icon.name: "dialog-cancel"
                onTriggered: nameDialog.close()
            },
            Kirigami.Action {
                text: App.tr("Save")
                icon.name: "dialog-ok"
                onTriggered: nameDialog.save()
            }
        ]

        QQC2.TextField {
            id: nameField

            maximumLength: 40
            onAccepted: nameDialog.save()
        }
    }

    ConfirmDialog {
        id: deleteQuestion

        subtitle: App.tr("This removes this fingerprint from Companion and the login screen. Your other fingerprints and password are not changed.")
        confirmText: App.tr("Delete")
        destructive: true
        onConfirmed: Fingerprint.remove(page.fingerToDelete)
    }
}
