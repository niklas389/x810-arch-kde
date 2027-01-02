// SPDX-License-Identifier: MIT
// Sensors: a compass that turns so that its N points to magnetic north, and
// what the accelerometer, the gyroscope, the magnetometer and the light sensor report.

pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import QtQuick.Shapes
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard
import GalaxyCompanion

FormCard.FormCardPage {
    // The sensors are only read while the page is on screen.
    onVisibleChanged: Sensors.active = visible
    Component.onCompleted: Sensors.active = visible
    Component.onDestruction: if (visible) Sensors.active = false

    FormCard.FormHeader {
        title: App.tr("Compass")
    }

    FormCard.FormSectionText {
        text: App.tr("Hold the tablet flat, away from magnets and the keyboard cover. If the heading drifts, move the tablet in a figure eight.")
    }

    FormCard.FormCard {
        Item {
            id: dial

            readonly property real radius: width / 2 - Kirigami.Units.smallSpacing * 2
            readonly property color ink: Kirigami.Theme.textColor

            Layout.alignment: Qt.AlignHCenter
            Layout.topMargin: Kirigami.Units.largeSpacing
            implicitWidth: Kirigami.Units.gridUnit * 13
            implicitHeight: implicitWidth

            Rectangle {
                anchors.centerIn: parent
                width: dial.radius * 2
                height: width
                radius: dial.radius
                color: Qt.alpha(dial.ink, 0.06)
                border.color: Qt.alpha(dial.ink, 0.35)
                border.width: 2
            }

            // The direction the top edge of the tablet faces.
            Shape {
                anchors.horizontalCenter: parent.horizontalCenter
                y: dial.height / 2 - dial.radius - 6

                ShapePath {
                    strokeWidth: 0
                    strokeColor: "transparent"
                    fillColor: Kirigami.Theme.highlightColor
                    startX: 0
                    startY: 0

                    PathLine { x: -7; y: 14 }
                    PathLine { x: 7; y: 14 }
                    PathLine { x: 0; y: 0 }
                }
            }

            Item {
                id: rose

                anchors.fill: parent
                visible: Sensors.hasHeading
                rotation: -Sensors.heading

                // A tick every 10 degrees, longer every 30.
                Repeater {
                    model: 36

                    Rectangle {
                        id: tick

                        required property int index

                        x: dial.width / 2 - width / 2
                        y: dial.height / 2 - dial.radius + 2
                        width: 1.5
                        height: index % 3 === 0 ? 12 : 5
                        color: Qt.alpha(dial.ink, 0.55)
                        transform: Rotation {
                            origin.x: 0.75
                            origin.y: dial.radius - 2
                            angle: tick.index * 10
                        }
                    }
                }

                Repeater {
                    model: [App.tr("N"), App.tr("E"), App.tr("S"), App.tr("W")]

                    QQC2.Label {
                        required property string modelData
                        required property int index

                        readonly property real angle: index * Math.PI / 2

                        x: dial.width / 2 + Math.sin(angle) * (dial.radius - 30) - width / 2
                        y: dial.height / 2 - Math.cos(angle) * (dial.radius - 30) - height / 2
                        text: modelData
                        font.pixelSize: 18
                        color: index === 0 ? Kirigami.Theme.negativeTextColor
                                           : Qt.alpha(dial.ink, 0.9)
                    }
                }

                // The needle: its red half points north.
                Shape {
                    x: dial.width / 2
                    y: dial.height / 2

                    ShapePath {
                        strokeColor: "transparent"
                        fillColor: Kirigami.Theme.negativeTextColor
                        startX: 0
                        startY: -(dial.radius - 48)

                        PathLine { x: -9; y: 0 }
                        PathLine { x: 9; y: 0 }
                        PathLine { x: 0; y: -(dial.radius - 48) }
                    }

                    ShapePath {
                        strokeColor: "transparent"
                        fillColor: Qt.alpha(dial.ink, 0.45)
                        startX: 0
                        startY: dial.radius - 48

                        PathLine { x: -9; y: 0 }
                        PathLine { x: 9; y: 0 }
                        PathLine { x: 0; y: dial.radius - 48 }
                    }
                }

                Rectangle {
                    anchors.centerIn: parent
                    width: 10
                    height: 10
                    radius: 5
                    color: Qt.alpha(dial.ink, 0.9)
                }
            }
        }

        Kirigami.Heading {
            Layout.fillWidth: true
            Layout.margins: Kirigami.Units.largeSpacing
            text: Sensors.readings.heading
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.Wrap
        }
    }

    FormCard.FormHeader {
        title: App.tr("Motion")
    }

    FormCard.FormCard {
        ValueDelegate {
            text: App.tr("Accelerometer")
            description: App.tr("X, Y, Z in m/s²")
            value: Sensors.readings.accelerometer
        }

        ValueDelegate {
            text: App.tr("Total acceleration")
            value: Sensors.readings.acceleration
        }

        ValueDelegate {
            text: App.tr("Screen orientation")
            value: Sensors.readings.orientation
        }

        ValueDelegate {
            text: App.tr("Gyroscope")
            description: App.tr("X, Y, Z in °/s")
            value: Sensors.readings.gyroscope
        }

        ValueDelegate {
            text: App.tr("Rotation speed")
            value: Sensors.readings.rotation
        }

        ValueDelegate {
            text: App.tr("Magnetometer")
            description: App.tr("X, Y, Z in µT")
            value: Sensors.readings.magnetometer
        }

        ValueDelegate {
            text: App.tr("Field strength")
            value: Sensors.readings.field
        }
    }

    FormCard.FormHeader {
        title: App.tr("Ambient light")
    }

    FormCard.FormCard {
        ValueDelegate {
            text: App.tr("Light level")
            value: Sensors.readings.light
        }
    }
}
