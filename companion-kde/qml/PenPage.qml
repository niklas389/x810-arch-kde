// SPDX-License-Identifier: MIT
// S Pen: where the pen is, its Bluetooth remote with air actions or pointer
// mode, what the digitizer reports, and a box to try the pen in.

pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard
import GalaxyCompanion

FormCard.FormCardPage {
    id: page

    readonly property var remote: Pen.remote

    // The silo and the tablet events are only read while the page is on screen.
    onVisibleChanged: Pen.active = visible
    Component.onCompleted: Pen.active = visible
    Component.onDestruction: Pen.active = false

    ServiceMessage {
        consequence: "The pen writes as usual, but its state, its remote and the settings below do nothing until it runs."
    }

    ColumnLayout {
        Layout.fillWidth: true
        Layout.topMargin: Kirigami.Units.gridUnit
        Layout.leftMargin: Kirigami.Units.gridUnit
        Layout.rightMargin: Kirigami.Units.gridUnit
        spacing: Kirigami.Units.smallSpacing

        Image {
            Layout.fillWidth: true
            Layout.preferredHeight: Kirigami.Units.gridUnit * 8
            visible: source.toString().length > 0
            source: Pen.status.picture
            fillMode: Image.PreserveAspectFit
            sourceSize.height: height
        }

        Kirigami.Heading {
            Layout.fillWidth: true
            level: 2
            text: Pen.status.pen
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.Wrap
        }

        QQC2.Label {
            Layout.fillWidth: true
            text: Pen.status.remote
            color: Kirigami.Theme.disabledTextColor
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.Wrap
        }
    }

    FormCard.FormHeader {
        title: App.tr("Information")
    }

    FormCard.FormCard {
        Repeater {
            model: Pen.info

            ValueDelegate {
                required property var modelData

                text: modelData.title
                value: modelData.value
            }
        }
    }

    FormCard.FormHeader {
        visible: page.remote.enabled
        title: App.tr("Battery")
    }

    FormCard.FormCard {
        visible: page.remote.enabled

        FormCard.FormTextDelegate {
            icon.name: Pen.status.battery.icon
            text: App.tr("S Pen battery")
            description: Pen.status.battery.note

            trailing: RowLayout {
                spacing: Kirigami.Units.smallSpacing

                QQC2.ProgressBar {
                    Layout.preferredWidth: Kirigami.Units.gridUnit * 8
                    from: 0
                    to: 100
                    value: Pen.status.battery.level
                }

                QQC2.Label {
                    text: Pen.status.battery.text
                    color: Kirigami.Theme.disabledTextColor
                }
            }
        }
    }

    FormCard.FormHeader {
        visible: Pen.features.dock
        title: App.tr("S Pen behaviour")
    }

    FormCard.FormSectionText {
        visible: Pen.features.dock
        text: App.tr("Control touch rejection and when the digitizer is active.")
    }

    FormCard.FormCard {
        visible: Pen.features.dock

        FormCard.FormSwitchDelegate {
            icon.name: "input-touchscreen-symbolic"
            text: App.tr("Ignore finger touches while hovering")
            description: App.tr("Reject finger input as soon as the S Pen approaches the screen.")
            checked: Preferences.values["ignore-finger-while-hovering"]
            onToggled: Preferences.setBoolean("ignore-finger-while-hovering", checked)
        }

        FormCard.FormSwitchDelegate {
            icon.name: "system-shutdown-symbolic"
            text: App.tr("Disable the digitizer while docked")
            description: App.tr("Ignore every S Pen on the screen while the bundled pen is inserted.")
            checked: Preferences.values["disable-digitizer-when-docked"]
            onToggled: Preferences.setBoolean("disable-digitizer-when-docked", checked)
        }

        FormCard.FormSwitchDelegate {
            icon.name: "view-visible-symbolic"
            text: App.tr("Show the pen when it goes back in")
            description: App.tr("A panel slides in from the silo edge with the pen's charge, and follows the screen when it rotates.")
            checked: Preferences.values["pen-dock-popup"]
            onToggled: Preferences.setBoolean("pen-dock-popup", checked)
        }
    }

    FormCard.FormSectionText {
        visible: Pen.features.dock
        text: "The panel that shows the pen is drawn by a GNOME Shell extension: on Plasma that switch has no effect yet."
    }

    FormCard.FormHeader {
        visible: Pen.features.remote
        title: App.tr("Remote features")
    }

    FormCard.FormSectionText {
        visible: Pen.features.remote
        text: App.tr("Use Bluetooth for air gestures or pointer mode.")
    }

    FormCard.FormCard {
        visible: Pen.features.remote

        FormCard.FormTextDelegate {
            visible: !page.remote.bluetooth
            icon.name: "network-bluetooth-inactive-symbolic"
            text: App.tr("Bluetooth is turned off")
            description: App.tr("Turn on Bluetooth to use S Pen remote features.")
        }

        FormCard.FormSwitchDelegate {
            enabled: page.remote.bluetooth
            icon.name: "network-bluetooth-symbolic"
            text: App.tr("Enable S Pen remote features")
            description: App.tr("When disabled, Bluetooth disconnects and the S Pen remains available for writing.")
            checked: page.remote.enabled
            onToggled: Pen.setRemoteEnabled(checked)
        }

        FormCard.FormComboBoxDelegate {
            // `page` is a property of this delegate's own.
            enabled: Pen.remote.enabled
            text: App.tr("Remote mode")
            description: App.tr("Air gestures and pointer mode cannot be used at the same time.")
            model: [App.tr("Air gestures"), App.tr("Pointer")]
            currentIndex: Pen.remote.pointer ? 1 : 0
            onActivated: index => Pen.setPointerMode(index === 1)
        }
    }

    FormCard.FormHeader {
        visible: page.remote.gestures
        title: App.tr("Air actions")
    }

    FormCard.FormSectionText {
        visible: page.remote.gestures
        text: App.tr("Choose what the S Pen button and each air gesture should do.")
    }

    FormCard.FormCard {
        visible: page.remote.gestures

        Repeater {
            model: Pen.features.gestures

            ActionDelegate {
                required property var modelData

                setting: modelData.setting
                chooser: actionChooser
                text: modelData.title
                description: modelData.subtitle
            }
        }
    }

    FormCard.FormHeader {
        visible: page.remote.pointerMode
        title: App.tr("Pointer mode")
    }

    FormCard.FormSectionText {
        visible: page.remote.pointerMode
        text: App.tr("Move the S Pen in the air like a Wii Remote. Its button acts as the primary mouse button and supports dragging. Automatic screen rotation is unavailable while this mode is active.")
    }

    FormCard.FormCard {
        visible: page.remote.pointerMode

        FormCard.FormSliderDelegate {
            label: App.tr("Sensitivity")
            description: App.tr("Controls how far the pointer moves.")
            from: 25
            to: 500
            stepSize: 5
            value: Preferences.values["pointer-sensitivity"]
            valueText: Math.round(value)
            onMoved: Preferences.setInt("pointer-sensitivity", Math.round(value))
        }

        FormCard.FormSliderDelegate {
            label: App.tr("Smoothing")
            description: App.tr("Reduces hand jitter at the cost of a little response time.")
            from: 0
            to: 90
            stepSize: 5
            value: Preferences.values["pointer-smoothing"]
            valueText: Math.round(value)
            onMoved: Preferences.setInt("pointer-smoothing", Math.round(value))
        }

        FormCard.FormSwitchDelegate {
            icon.name: "speedometer-symbolic"
            text: App.tr("Pointer acceleration")
            description: App.tr("Move farther when the S Pen is swung faster.")
            checked: Preferences.values["pointer-acceleration"]
            onToggled: Preferences.setBoolean("pointer-acceleration", checked)
        }
    }

    FormCard.FormHeader {
        title: App.tr("Try the S Pen")
        actions: Kirigami.Action {
            icon.name: "edit-clear-symbolic"
            text: App.tr("Clear")
            onTriggered: {
                box.strokes = [];
                box.requestPaint();
            }
        }
    }

    FormCard.FormSectionText {
        text: App.tr("Write or draw in the box. The line follows the pressure; the readings show what the pen reports.")
    }

    FormCard.FormCard {
        Canvas {
            id: box

            // Each stroke is a list of [x, y, pressure].
            property var strokes: []
            property bool drawing: false
            property string readout: Pen.readoutHint

            Layout.fillWidth: true
            implicitHeight: Kirigami.Units.gridUnit * 12

            onPaint: {
                const context = getContext("2d");
                context.clearRect(0, 0, width, height);
                context.strokeStyle = Kirigami.Theme.textColor;
                context.fillStyle = Kirigami.Theme.textColor;
                context.lineCap = "round";
                for (const stroke of strokes) {
                    for (let i = 1; i < stroke.length; i++) {
                        const [x0, y0, p0] = stroke[i - 1];
                        const [x1, y1, p1] = stroke[i];
                        context.lineWidth = 1 + 7 * (p0 + p1) / 2;
                        context.beginPath();
                        context.moveTo(x0, y0);
                        context.lineTo(x1, y1);
                        context.stroke();
                    }
                    if (stroke.length === 1) {
                        const [x, y, p] = stroke[0];
                        context.beginPath();
                        context.arc(x, y, (1 + 7 * p) / 2, 0, 2 * Math.PI);
                        context.fill();
                    }
                }
            }

            Connections {
                target: Pen

                function onStylus(sceneX, sceneY, pressure, phase, readout) {
                    const point = box.mapFromItem(null, sceneX, sceneY);
                    if (!box.contains(point)) {
                        box.drawing = false;
                        return;
                    }
                    box.readout = readout;
                    penNear.restart();
                    if (phase === "down") {
                        box.drawing = true;
                        box.strokes.push([]);
                    }
                    if (box.drawing && phase !== "up") {
                        box.strokes[box.strokes.length - 1].push([point.x, point.y, pressure]);
                        box.requestPaint();
                    }
                    if (phase === "up") {
                        box.drawing = false;
                    }
                }
            }

            // While the pen is over the box, the page must not scroll under it.
            Timer {
                id: penNear

                interval: 1000
            }

            MouseArea {
                anchors.fill: parent
                enabled: penNear.running
                preventStealing: true
            }
        }

        FormCard.FormDelegateSeparator {}

        FormCard.FormTextDelegate {
            text: box.readout
        }
    }

    ActionChooser {
        id: actionChooser
    }
}
