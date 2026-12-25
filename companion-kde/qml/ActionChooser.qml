// SPDX-License-Identifier: MIT
// The dialogs that choose an action: the list of actions, and for three of
// them what they are for: an application, a key or a command.

pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import GalaxyCompanion

Item {
    id: chooser

    property string setting
    readonly property var current: setting ? Actions.shown[setting] : ({action: "", target: ""})

    // What the setting has for `action`: an application's file is no command.
    function target(action) {
        return current.action === action ? current.target : "";
    }

    function choose(settingName, title) {
        setting = settingName;
        actionDialog.title = App.tr("Action for {title}").replace("{title}", title);
        actionDialog.open();
    }

    function picked(choice) {
        actionDialog.close();
        if (!choice.needsTarget) {
            Actions.choose(setting, choice.action);
        } else if (choice.action === "app") {
            applicationDialog.open();
        } else if (choice.action === "key") {
            keyDialog.open();
        } else {
            commandDialog.open();
        }
    }

    Kirigami.Dialog {
        id: actionDialog

        padding: 0
        preferredWidth: Kirigami.Units.gridUnit * 22

        ListView {
            implicitWidth: Kirigami.Units.gridUnit * 22
            implicitHeight: contentHeight
            model: actionDialog.visible ? Actions.choices(chooser.setting) : []

            delegate: QQC2.RadioDelegate {
                required property var modelData

                width: ListView.view.width
                text: modelData.label
                icon.name: modelData.icon
                checked: modelData.action === chooser.current.action
                onClicked: chooser.picked(modelData)
            }
        }
    }

    Kirigami.Dialog {
        id: applicationDialog

        property var applications: []

        title: App.tr("Choose an application")
        padding: 0
        preferredWidth: Kirigami.Units.gridUnit * 24

        onAboutToShow: {
            search.text = "";
            applications = Actions.applications();
        }

        // The search takes the title's place, as in Kirigami's SearchDialog.
        header: QQC2.ToolBar {
            contentItem: RowLayout {
                spacing: Kirigami.Units.smallSpacing

                Kirigami.SearchField {
                    id: search

                    Layout.fillWidth: true
                    placeholderText: App.tr("Search applications")
                }

                QQC2.ToolButton {
                    icon.name: "dialog-close"
                    text: App.tr("Cancel")
                    display: QQC2.AbstractButton.IconOnly
                    onClicked: applicationDialog.close()
                }
            }
        }

        ListView {
            implicitWidth: Kirigami.Units.gridUnit * 24
            implicitHeight: Kirigami.Units.gridUnit * 26
            clip: true
            // As upstream's chooser searches: the name and the desktop file.
            model: applicationDialog.applications.filter(application =>
                (application.name + " " + application.id).toLowerCase()
                    .includes(search.text.trim().toLowerCase()))

            delegate: QQC2.ItemDelegate {
                id: application

                required property var modelData

                width: ListView.view.width
                text: modelData.name
                highlighted: modelData.id === chooser.target("app")
                onClicked: {
                    Actions.chooseWithTarget(chooser.setting, "app", modelData.id);
                    applicationDialog.close();
                }

                contentItem: Kirigami.IconTitleSubtitle {
                    icon.source: application.modelData.icon
                    title: application.modelData.name
                    subtitle: application.modelData.id
                    selected: application.highlighted
                }
            }
        }
    }

    Kirigami.Dialog {
        id: keyDialog

        // evdev codes: the modifiers that are held, and the key (0: none).
        property var modifiers: []
        property int key: 0
        readonly property string chord: Actions.chord(modifiers, key)

        function toggleModifier(code) {
            modifiers = modifiers.includes(code) ? modifiers.filter(held => held !== code)
                                                 : modifiers.concat([code]);
        }

        title: App.tr("Simulate a key")
        preferredWidth: Kirigami.Units.gridUnit * 46

        onAboutToShow: {
            const held = Actions.splitChord(chooser.target("key"));
            modifiers = held.modifiers;
            key = held.key;
        }
        onOpened: keyboard.forceActiveFocus()

        customFooterActions: Kirigami.Action {
            text: App.tr("Save")
            icon.name: "document-save"
            enabled: keyDialog.chord.length > 0
            onTriggered: {
                Actions.chooseWithTarget(chooser.setting, "key", keyDialog.chord);
                keyDialog.close();
            }
        }

        ColumnLayout {
            spacing: Kirigami.Units.largeSpacing

            Kirigami.IconTitleSubtitle {
                Layout.fillWidth: true
                Layout.margins: Kirigami.Units.largeSpacing
                icon.name: "input-keyboard-symbolic"
                title: App.tr("Choose a key on screen or press it on a physical keyboard")
                subtitle: App.tr("Toggle modifiers, choose a key if needed, then save the combination.")
                wrapMode: Text.Wrap
            }

            // Wider than a narrow window: the rows scroll sideways.
            Flickable {
                id: keys

                readonly property bool scrolls: contentWidth > width

                Layout.fillWidth: true
                Layout.leftMargin: Kirigami.Units.largeSpacing
                Layout.rightMargin: Kirigami.Units.largeSpacing
                implicitWidth: keyboard.width
                implicitHeight: keyboard.height + (scrolls ? keysBar.height : 0)
                contentWidth: keyboard.width
                contentHeight: keyboard.height
                clip: true
                boundsBehavior: Flickable.StopAtBounds

                QQC2.ScrollBar.horizontal: QQC2.ScrollBar {
                    id: keysBar

                    policy: keys.scrolls ? QQC2.ScrollBar.AlwaysOn : QQC2.ScrollBar.AlwaysOff
                }

                Column {
                    id: keyboard

                    // Upstream's key sizes are in its pixels.
                    readonly property real unit: Kirigami.Units.gridUnit / 18

                    spacing: Kirigami.Units.smallSpacing
                    focus: true

                    // A key pressed on a real keyboard chooses itself.
                    Keys.onPressed: event => {
                        const pressed = Actions.physicalKey(event.key, event.nativeScanCode);
                        if (pressed.kind === "modifier") {
                            keyDialog.toggleModifier(pressed.code);
                        } else if (pressed.kind === "key") {
                            keyDialog.key = pressed.code;
                        }
                        event.accepted = pressed.kind !== undefined;
                    }

                    Repeater {
                        model: Actions.keyRows

                        Row {
                            id: keyRow

                            required property var modelData

                            anchors.horizontalCenter: parent.horizontalCenter
                            spacing: Kirigami.Units.smallSpacing

                            Repeater {
                                model: keyRow.modelData

                                QQC2.Button {
                                    required property var modelData

                                    width: modelData.width * keyboard.unit
                                    height: 42 * keyboard.unit
                                    // The focus stays on the rows, for the real keyboard.
                                    focusPolicy: Qt.NoFocus
                                    text: modelData.label
                                    checkable: true
                                    checked: modelData.modifier
                                        ? keyDialog.modifiers.includes(modelData.code)
                                        : keyDialog.key === modelData.code
                                    onClicked: {
                                        if (modelData.modifier) {
                                            keyDialog.toggleModifier(modelData.code);
                                        } else {
                                            keyDialog.key = modelData.code;
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }

            Kirigami.Heading {
                Layout.fillWidth: true
                Layout.margins: Kirigami.Units.largeSpacing
                level: 2
                text: Actions.chordLabel(keyDialog.chord)
                color: Kirigami.Theme.highlightColor
                wrapMode: Text.Wrap
            }
        }
    }

    Kirigami.Dialog {
        id: commandDialog

        title: App.tr("Run a command")
        preferredWidth: Kirigami.Units.gridUnit * 24
        padding: Kirigami.Units.largeSpacing

        onAboutToShow: command.text = chooser.target("command")
        onOpened: command.forceActiveFocus()

        customFooterActions: [
            Kirigami.Action {
                text: App.tr("Cancel")
                icon.name: "dialog-cancel"
                onTriggered: commandDialog.close()
            },
            Kirigami.Action {
                text: App.tr("Save")
                icon.name: "document-save"
                enabled: command.text.trim().length > 0
                onTriggered: {
                    Actions.chooseWithTarget(chooser.setting, "command", command.text);
                    commandDialog.close();
                }
            }
        ]

        ColumnLayout {
            spacing: Kirigami.Units.largeSpacing

            QQC2.Label {
                Layout.fillWidth: true
                text: App.tr("Enter the command exactly as it should run in your user session.")
                wrapMode: Text.Wrap
            }

            QQC2.TextField {
                id: command

                Layout.fillWidth: true
                placeholderText: App.tr("Command to execute")
            }
        }
    }
}
