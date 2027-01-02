// SPDX-License-Identifier: MIT
// GPS: whether the receiver finds the position, where the satellites stand in
// the sky, and how strong each one's signal is.

pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import QtQuick.Window
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard
import GalaxyCompanion

FormCard.FormCardPage {
    id: page

    // The receiver only works while the page is on screen.
    readonly property bool shown: visible && Window.visibility !== Window.Minimized

    onShownChanged: Gps.active = shown
    Component.onCompleted: Gps.active = shown
    Component.onDestruction: if (shown) Gps.active = false

    FormCard.FormHeader {
        title: "GPS test"
    }

    FormCard.FormCard {
        FormCard.FormTextDelegate {
            text: Gps.readings.title
            description: Gps.readings.text
            icon.name: Gps.failed ? "dialog-warning" : Gps.found ? "emblem-ok-symbolic" : "gps-symbolic"
        }
    }

    FormCard.FormSectionText {
        text: "GPS works best outdoors with a clear view of the sky. Your position stays on this tablet."
    }

    FormCard.FormHeader {
        title: "Satellites"
    }

    FormCard.FormCard {
        Item {
            id: sky

            readonly property real radius: width / 2 - Kirigami.Units.gridUnit
            readonly property color ink: Kirigami.Theme.textColor

            Layout.alignment: Qt.AlignHCenter
            Layout.topMargin: Kirigami.Units.largeSpacing
            implicitWidth: Kirigami.Units.gridUnit * 17
            implicitHeight: implicitWidth

            // The horizon, 30 and 60 degrees above it; overhead is the middle.
            Repeater {
                model: 3

                Rectangle {
                    required property int index

                    anchors.centerIn: parent
                    width: sky.radius * 2 * (3 - index) / 3
                    height: width
                    radius: width / 2
                    color: index === 0 ? Qt.alpha(sky.ink, 0.06) : "transparent"
                    border.color: Qt.alpha(sky.ink, index === 0 ? 0.35 : 0.15)
                    border.width: index === 0 ? 2 : 1
                }
            }

            Repeater {
                model: [App.tr("N"), App.tr("E"), App.tr("S"), App.tr("W")]

                QQC2.Label {
                    required property string modelData
                    required property int index

                    readonly property real angle: index * Math.PI / 2
                    readonly property real reach: sky.radius + Kirigami.Units.gridUnit / 2

                    x: sky.width / 2 + Math.sin(angle) * reach - width / 2
                    y: sky.height / 2 - Math.cos(angle) * reach - height / 2
                    text: modelData
                    font: Kirigami.Theme.smallFont
                    color: index === 0 ? Kirigami.Theme.negativeTextColor : Qt.alpha(sky.ink, 0.8)
                }
            }

            Repeater {
                // A number, so that the dots stay and only move.
                model: Gps.satellites.length

                Rectangle {
                    id: dot

                    required property int index

                    readonly property var satellite: Gps.satellites[index] ?? ({})
                    readonly property real angle: (satellite.azimuth ?? 0) * Math.PI / 180
                    readonly property real reach: sky.radius * (90 - (satellite.elevation ?? 0)) / 90

                    visible: satellite.placed ?? false
                    x: sky.width / 2 + Math.sin(angle) * reach - width / 2
                    y: sky.height / 2 - Math.cos(angle) * reach - height / 2
                    // The ones in use lie on top of the others.
                    z: satellite.used ? 1 : 0
                    width: name.implicitWidth + Kirigami.Units.smallSpacing * 2
                    height: name.implicitHeight + 2
                    radius: height / 2
                    color: satellite.used ? Kirigami.Theme.highlightColor
                                          : Kirigami.Theme.backgroundColor
                    border.color: satellite.used ? Kirigami.Theme.highlightColor
                                                 : Qt.alpha(sky.ink, satellite.tracked ? 0.6 : 0.2)
                    border.width: 1

                    QQC2.Label {
                        id: name

                        anchors.centerIn: parent
                        text: dot.satellite.label ?? ""
                        font: Kirigami.Theme.smallFont
                        color: dot.satellite.used ? Kirigami.Theme.highlightedTextColor
                                                  : Qt.alpha(sky.ink, dot.satellite.tracked ? 0.9 : 0.45)
                    }
                }
            }
        }

        ValueDelegate {
            text: "Used for the position"
            value: Gps.readings.used
        }

        ValueDelegate {
            text: "With a signal"
            description: Gps.readings.systems
            value: Gps.readings.tracked
        }
    }

    FormCard.FormSectionText {
        text: "The middle of the circle is straight above you, the edge is the horizon. Filled satellites are used for the position."
    }

    FormCard.FormHeader {
        title: "Position"
    }

    FormCard.FormCard {
        ValueDelegate {
            text: "Latitude"
            value: Gps.readings.latitude
        }

        ValueDelegate {
            text: "Longitude"
            value: Gps.readings.longitude
        }

        ValueDelegate {
            text: "Accuracy"
            value: Gps.readings.accuracy
        }

        ValueDelegate {
            text: "Altitude"
            description: "GPS altitude can differ from the height above sea level by up to 100 m."
            value: Gps.readings.altitude
        }

        ValueDelegate {
            text: "Speed"
            value: Gps.readings.speed
        }

        ValueDelegate {
            text: "Direction of travel"
            value: Gps.readings.direction
        }

        ValueDelegate {
            text: "Satellite time"
            value: Gps.readings.time
        }
    }

    FormCard.FormHeader {
        visible: assistCard.visible
        title: "Faster positioning"
    }

    FormCard.FormSectionText {
        visible: assistCard.visible
        text: "Finds your position sooner with satellite data from the internet: a small file, downloaded every few days while you use GPS. The server never learns your position."
    }

    FormCard.FormCard {
        id: assistCard

        visible: Gps.assist.available

        FormCard.FormRadioDelegate {
            text: "GrapheneOS"
            description: "Best for privacy. The chip maker doesn't see your tablet."
            enabled: !Gps.assist.busy
            checked: Gps.assist.choice === "grapheneos"
            onClicked: Gps.setAssist("grapheneos")
        }

        FormCard.FormRadioDelegate {
            text: "Qualcomm"
            description: "Directly from the maker of the GPS chip."
            enabled: !Gps.assist.busy
            checked: Gps.assist.choice === "qualcomm"
            onClicked: Gps.setAssist("qualcomm")
        }

        // Only there once it was set on the command line.
        FormCard.FormRadioDelegate {
            visible: Gps.assist.choice.startsWith("https://")
            text: "Your own server"
            description: visible ? Gps.assist.choice : ""
            checked: visible
        }

        FormCard.FormRadioDelegate {
            text: "Off"
            description: "Downloads nothing. Finding your position can take longer."
            enabled: !Gps.assist.busy
            checked: Gps.assist.choice === "off"
            onClicked: Gps.setAssist("off")
        }

        ValueDelegate {
            visible: Gps.assist.choice !== "off"
            text: "Last updated"
            value: Gps.assist.updated
        }
    }

    FormCard.FormHeader {
        visible: Gps.satellites.length > 0
        title: "Signal strength"
    }

    FormCard.FormCard {
        visible: Gps.satellites.length > 0

        Repeater {
            model: Gps.satellites.length

            FormCard.AbstractFormDelegate {
                id: row

                required property int index

                readonly property var satellite: Gps.satellites[index] ?? ({})

                background: null

                contentItem: RowLayout {
                    spacing: Kirigami.Units.largeSpacing

                    ColumnLayout {
                        spacing: 0
                        // A layout fills by itself and would leave the bar nothing.
                        Layout.fillWidth: false
                        Layout.preferredWidth: Kirigami.Units.gridUnit * 7

                        QQC2.Label {
                            Layout.fillWidth: true
                            text: row.satellite.name ?? ""
                            elide: Text.ElideRight
                        }

                        QQC2.Label {
                            Layout.fillWidth: true
                            visible: text !== ""
                            text: row.satellite.details ?? ""
                            font: Kirigami.Theme.smallFont
                            color: Kirigami.Theme.disabledTextColor
                            elide: Text.ElideRight
                        }
                    }

                    Rectangle {
                        objectName: "signalBar"
                        Layout.fillWidth: true
                        implicitHeight: Kirigami.Units.smallSpacing * 2
                        radius: height / 2
                        color: Qt.alpha(Kirigami.Theme.textColor, 0.1)

                        Rectangle {
                            width: parent.width * (row.satellite.level ?? 0)
                            height: parent.height
                            radius: height / 2
                            color: row.satellite.used ? Kirigami.Theme.highlightColor
                                                      : Qt.alpha(Kirigami.Theme.textColor, 0.4)
                        }
                    }

                    QQC2.Label {
                        Layout.preferredWidth: Kirigami.Units.gridUnit * 4
                        text: row.satellite.signal ?? ""
                        horizontalAlignment: Text.AlignRight
                        color: Kirigami.Theme.disabledTextColor
                    }
                }
            }
        }
    }
}
