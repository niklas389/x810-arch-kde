// SPDX-License-Identifier: MIT
// Rounded corners for the tablet's built-in screen, as One UI draws them:
// four small black masks on the compositor's overlay layer, one per corner.
// They take no input and reserve no space, so everything behaves as before
// and only the corner pixels are covered.
//
//   qml6 screen-corners.qml -- [RADIUS [OUTPUT]]
//
// RADIUS is in panel pixels (default 20), OUTPUT the name of the output to
// round (default DSI-1; "*" for every output).  An external monitor is left
// alone.
import QtQuick
import QtQuick.Window
import org.kde.layershell as LayerShell

QtObject {
    id: root

    readonly property var args: {
        const all = Qt.application.arguments
        const at = all.indexOf("--")
        return at < 0 ? [] : all.slice(at + 1)
    }
    readonly property real radius: Number(args[0]) > 0 ? Number(args[0]) : 20
    readonly property string output: args[1] || "DSI-1"

    readonly property var corners: [
        { top: true, left: true }, { top: true, left: false },
        { top: false, left: true }, { top: false, left: false },
    ]
    readonly property var masks: {
        const list = []
        for (const screen of Qt.application.screens) {
            if (root.output !== "*" && screen.name !== root.output)
                continue
            for (const corner of root.corners)
                list.push({ screen: screen, top: corner.top, left: corner.left })
        }
        return list
    }

    property Instantiator windows: Instantiator {
        model: root.masks
        delegate: Window {
            id: mask
            required property var modelData

            // RADIUS counts panel pixels; windows are sized in scaled ones.
            readonly property real r: Math.ceil(root.radius / modelData.screen.devicePixelRatio)

            screen: modelData.screen
            width: r
            height: r
            color: "transparent"
            flags: Qt.FramelessWindowHint | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus
            visible: true

            LayerShell.Window.scope: "gts9p-screen-corners"
            LayerShell.Window.layer: LayerShell.Window.LayerOverlay
            LayerShell.Window.anchors: (modelData.top ? LayerShell.Window.AnchorTop : LayerShell.Window.AnchorBottom)
                                     | (modelData.left ? LayerShell.Window.AnchorLeft : LayerShell.Window.AnchorRight)
            // -1: sit in the real corner, whatever panels have reserved.
            LayerShell.Window.exclusionZone: -1
            LayerShell.Window.keyboardInteractivity: LayerShell.Window.KeyboardInteractivityNone

            // A black ring whose hole is the visible, rounded screen area:
            // this window shows the one quarter of it that lies in its corner.
            Rectangle {
                // Centre of the ring: one radius in from the screen corner.
                x: mask.modelData.left ? -mask.r : -2 * mask.r
                y: mask.modelData.top ? -mask.r : -2 * mask.r
                width: 4 * mask.r
                height: 4 * mask.r
                radius: 2 * mask.r
                color: "transparent"
                border.color: "black"
                border.width: mask.r
                antialiasing: true
            }
        }
    }
}
