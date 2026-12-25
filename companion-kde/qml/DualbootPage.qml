// SPDX-License-Identifier: MIT
// Dualboot: which system starts next, how the storage is shared, and the
// restarts into recovery and Download mode.  The page only asks upstream's
// helpers and reports what they say; the password prompt is theirs.

pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard
import GalaxyCompanion

FormCard.FormCardPage {
    id: page

    // Only one system is saved: nothing to switch between.
    readonly property bool single: Dualboot.view.face === "empty"

    function storageColor(kind) {
        if (kind === "android") {
            return Qt.alpha(Kirigami.Theme.positiveTextColor, 0.55);
        }
        return Qt.alpha(Kirigami.Theme.highlightColor, kind === "used" ? 1 : 0.28);
    }

    Component.onCompleted: Dualboot.refresh()

    ColumnLayout {
        Layout.fillWidth: true
        Layout.margins: Kirigami.Units.gridUnit * 2
        visible: page.single
        spacing: Kirigami.Units.largeSpacing

        Kirigami.Icon {
            Layout.alignment: Qt.AlignHCenter
            Layout.preferredWidth: Kirigami.Units.iconSizes.huge
            Layout.preferredHeight: Kirigami.Units.iconSizes.huge
            source: "drive-multidisk-symbolic"
        }

        Kirigami.Heading {
            Layout.fillWidth: true
            text: App.tr("Dual boot is not set up")
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.Wrap
        }

        QQC2.Label {
            Layout.fillWidth: true
            text: App.tr("Only one system is saved. Start Android once and open the Dualboot app there: it saves Android's boot partitions, and then either system can restart into the other.")
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.Wrap
        }
    }

    FormCard.FormHeader {
        visible: !page.single
        title: App.tr("Systems")
    }

    FormCard.FormSectionText {
        visible: !page.single
        text: Dualboot.features.systemsDescription
    }

    FormCard.FormCard {
        visible: !page.single

        Repeater {
            model: Dualboot.view.rows

            FormCard.AbstractFormDelegate {
                id: system

                required property var modelData

                background: null
                text: modelData.title

                contentItem: ColumnLayout {
                    spacing: Kirigami.Units.smallSpacing

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: Kirigami.Units.largeSpacing

                        Kirigami.Icon {
                            Layout.preferredWidth: Kirigami.Units.iconSizes.smallMedium
                            Layout.preferredHeight: Kirigami.Units.iconSizes.smallMedium
                            visible: system.modelData.icon.length > 0
                            source: system.modelData.icon
                        }

                        Kirigami.TitleSubtitle {
                            Layout.fillWidth: true
                            title: system.modelData.title
                            subtitle: system.modelData.subtitle
                            wrapMode: Text.Wrap
                        }

                        Kirigami.Icon {
                            Layout.preferredWidth: Kirigami.Units.iconSizes.small
                            Layout.preferredHeight: Kirigami.Units.iconSizes.small
                            visible: system.modelData.running
                            source: "object-select-symbolic"
                            color: Kirigami.Theme.highlightColor
                        }
                    }

                    RowLayout {
                        Layout.alignment: Qt.AlignRight
                        visible: system.modelData.actions.length > 0
                        spacing: Kirigami.Units.smallSpacing

                        Repeater {
                            model: system.modelData.actions

                            QQC2.Button {
                                required property var modelData

                                enabled: !Dualboot.busy
                                text: modelData.label
                                highlighted: modelData.suggested
                                onClicked: page.askSwitch(system.modelData.title, modelData)
                            }
                        }
                    }
                }
            }
        }
    }

    FormCard.FormHeader {
        visible: !page.single
        title: App.tr("Storage")
    }

    FormCard.FormSectionText {
        visible: !page.single
        text: App.tr("Each system has its own share of the internal storage.")
    }

    FormCard.FormCard {
        visible: !page.single && Dualboot.view.storage !== null

        ColumnLayout {
            Layout.fillWidth: true
            Layout.margins: Kirigami.Units.largeSpacing
            spacing: Kirigami.Units.largeSpacing

            // One bar for the whole disk, split by system.
            Rectangle {
                id: bar

                Layout.fillWidth: true
                implicitHeight: Kirigami.Units.gridUnit
                radius: height / 2
                color: Qt.alpha(Kirigami.Theme.textColor, 0.18)
                clip: true

                Row {
                    Repeater {
                        model: Dualboot.view.storage ? Dualboot.view.storage.segments : []

                        Rectangle {
                            required property var modelData

                            width: bar.width * modelData.fraction
                            height: bar.height
                            color: page.storageColor(modelData.kind)
                        }
                    }
                }
            }

            Flow {
                Layout.fillWidth: true
                spacing: Kirigami.Units.gridUnit

                Repeater {
                    model: Dualboot.view.storage ? Dualboot.view.storage.legend : []

                    RowLayout {
                        id: share

                        required property var modelData

                        spacing: Kirigami.Units.smallSpacing

                        Rectangle {
                            implicitWidth: Kirigami.Units.gridUnit * 0.7
                            implicitHeight: implicitWidth
                            radius: width / 2
                            color: page.storageColor(share.modelData.kind)
                        }

                        Kirigami.TitleSubtitle {
                            title: share.modelData.title
                            subtitle: share.modelData.detail
                        }
                    }
                }
            }

            QQC2.Label {
                Layout.fillWidth: true
                text: App.tr("Android's usage cannot be read from Linux: it encrypts its data.")
                color: Kirigami.Theme.disabledTextColor
                font: Kirigami.Theme.smallFont
                wrapMode: Text.Wrap
            }
        }
    }

    // What the last switch or restart reported.
    Kirigami.InlineMessage {
        Layout.fillWidth: true
        Layout.margins: Kirigami.Units.largeSpacing
        visible: Dualboot.progress.length > 0
        text: Dualboot.progress
    }

    FormCard.FormHeader {
        visible: Dualboot.features.rebootModes.length > 0
        title: App.tr("Restart into")
    }

    FormCard.FormCard {
        visible: Dualboot.features.rebootModes.length > 0

        Repeater {
            model: Dualboot.features.rebootModes

            FormCard.FormTextDelegate {
                id: rebootMode

                required property var modelData

                icon.name: modelData.icon
                text: modelData.title
                description: modelData.subtitle

                trailing: QQC2.Button {
                    enabled: !Dualboot.busy
                    text: App.tr("Restart")
                    onClicked: page.askRestart(rebootMode.modelData)
                }
            }
        }
    }

    FormCard.FormHeader {
        visible: !page.single && Dualboot.features.noask
        title: App.tr("Password")
    }

    FormCard.FormCard {
        visible: !page.single && Dualboot.features.noask

        FormCard.FormSwitchDelegate {
            enabled: Dualboot.noask.known && !Dualboot.noask.busy
            icon.name: "dialog-password"
            text: App.tr("Switch systems without the password")
            // Upstream's sentence starts "There is no confirmation window: the
            // password is the confirmation."  This window has one.
            description: "Without the password, anyone holding the unlocked device can "
                + "restart it into the other system."
            checked: Dualboot.noask.enabled
            onToggled: Dualboot.setNoask(checked)
        }
    }

    FormCard.FormHeader {
        visible: Dualboot.features.factoryReset
        title: App.tr("Factory reset")
    }

    FormCard.FormCard {
        visible: Dualboot.features.factoryReset

        FormCard.FormTextDelegate {
            icon.name: "edit-clear-all-symbolic"
            text: App.tr("Erase all data")
            description: App.tr("Removes every account and its files, and starts again from the first-time setup. The system and installed software stay.")

            trailing: QQC2.Button {
                text: App.tr("Erase…")
                onClicked: eraseQuestion.open()
            }
        }
    }

    // Upstream asks nothing here: its polkit password prompt is the
    // confirmation, and "Switch systems without the password" removes that.
    // These texts are ours, so they are English in every language.
    function askSwitch(system, action) {
        if (action.reboot) {
            restartQuestion.title = "Restart into " + system + "?";
            restartQuestion.subtitle = "The boot partitions are written with the images of "
                + system + " and the device restarts right away. Unsaved work in open "
                + "applications is lost.";
            restartQuestion.confirmText = "Write and restart";
        } else {
            restartQuestion.title = "Start " + system + " on the next restart?";
            restartQuestion.subtitle = "The boot partitions are written now with the images of "
                + system + ". The device keeps running; " + system
                + " starts the next time it restarts.";
            restartQuestion.confirmText = "Write boot partitions";
        }
        restartQuestion.run = () => Dualboot.switchTo(action.set, action.reboot);
        restartQuestion.open();
    }

    function askRestart(mode) {
        restartQuestion.title = "Restart into " + mode.title + "?";
        restartQuestion.subtitle = "The device restarts right away. Unsaved work in open "
            + "applications is lost.";
        restartQuestion.confirmText = "Restart the device";
        restartQuestion.run = () => Dualboot.rebootInto(mode.mode);
        restartQuestion.open();
    }

    ConfirmDialog {
        id: restartQuestion

        property var run: null

        onConfirmed: {
            if (run !== null) {
                run();
            }
        }
        onClosed: run = null
    }

    ConfirmDialog {
        id: eraseQuestion

        title: App.tr("Erase all data?")
        subtitle: App.tr("The device restarts and erases every account with all of its files, saved Wi-Fi networks, Bluetooth pairings, fingerprints and settings. Then it starts the first-time setup, as when it was new.\n\nThe system, installed software and the way back to Android are kept. This cannot be undone: copy anything you want to keep first.")
        confirmText: App.tr("Erase and restart")
        destructive: true
        onConfirmed: Dualboot.factoryReset()
    }
}
