// SPDX-License-Identifier: MIT
// Rounded corners for the tablet's built-in screen, as One UI draws them:
// four small black masks on the compositor's overlay layer, one per corner.
// They take no input and reserve no space, so everything behaves as before
// and only the corner pixels are covered.
//
//   qml6 screen-corners.qml -- [RADIUS [OUTPUT [PANEL]]]
//
// RADIUS is in panel pixels (default 20), OUTPUT the name of the output to
// round (default DSI-1; "*" for every output), PANEL the pixels of that
// output's mode, long side first (default 2800x1752).  An external monitor
// is left alone.
//
// The masks are exact in panel pixels at any scale Plasma is set to.  Two
// things stand in the way with a fractional scale such as 2.15, and neither
// can be asked of Qt:
//  - Screen.devicePixelRatio is the next whole number (3), not the scale.
//    The scale is the panel's pixels over the screen's size, rounded to the
//    1/120 steps a compositor can announce.
//  - A window is placed and sized in whole logical pixels, and a surface
//    anchored to the right or bottom edge ends some pixels short of an edge
//    that is not on a whole logical pixel.  So every mask is anchored to the
//    top left corner and put in place with margins, at a position and with a
//    size that are whole numbers of panel pixels too (whole multiples of
//    `step`), and draws its corner at the offset the real edge has inside it.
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
    readonly property var panel: {
        const sides = (args[2] || "2800x1752").split("x").map(Number)
        return sides.length === 2 && sides[0] > 0 && sides[1] > 0
            ? [Math.max(sides[0], sides[1]), Math.min(sides[0], sides[1])] : [2800, 1752]
    }
    property color colour: "black"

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

    function gcd(a, b) {
        return b ? gcd(b, a % b) : a
    }

    property Instantiator windows: Instantiator {
        model: root.masks
        delegate: Window {
            id: mask
            required property var modelData

            readonly property bool known: modelData.screen.name === root.output
            readonly property bool wide: modelData.screen.width >= modelData.screen.height
            // The scale in 1/120: from the panel's pixels where they are known.
            readonly property int scale120: known
                ? Math.round((wide ? root.panel[0] : root.panel[1]) / modelData.screen.width * 120)
                : Math.round(modelData.screen.devicePixelRatio * 120)
            readonly property real scale: scale120 / 120
            // The output in panel pixels.
            readonly property int pixelsX: known ? (wide ? root.panel[0] : root.panel[1])
                                                 : Math.round(modelData.screen.width * scale)
            readonly property int pixelsY: known ? (wide ? root.panel[1] : root.panel[0])
                                                 : Math.round(modelData.screen.height * scale)
            // So many logical pixels are a whole number of panel pixels.
            readonly property int step: 120 / root.gcd(scale120, 120)
            // The window: from the last step at or before the corner square
            // to the first step at or behind the edge.
            readonly property int fromX: modelData.left ? 0
                : Math.floor((pixelsX - root.radius) / scale / step) * step
            readonly property int fromY: modelData.top ? 0
                : Math.floor((pixelsY - root.radius) / scale / step) * step
            readonly property int toX: modelData.left ? Math.ceil(root.radius / scale / step) * step
                : Math.ceil(pixelsX / scale / step) * step
            readonly property int toY: modelData.top ? Math.ceil(root.radius / scale / step) * step
                : Math.ceil(pixelsY / scale / step) * step
            // The corner square inside it, in logical pixels.
            readonly property real r: root.radius / scale
            readonly property real squareX: (modelData.left ? 0 : (pixelsX - root.radius) / scale) - fromX
            readonly property real squareY: (modelData.top ? 0 : (pixelsY - root.radius) / scale) - fromY

            screen: modelData.screen
            width: toX - fromX
            height: toY - fromY
            color: "transparent"
            flags: Qt.FramelessWindowHint | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus
            visible: true

            LayerShell.Window.scope: "gts9p-screen-corners"
            LayerShell.Window.layer: LayerShell.Window.LayerOverlay
            LayerShell.Window.anchors: LayerShell.Window.AnchorTop | LayerShell.Window.AnchorLeft
            LayerShell.Window.margins.left: fromX
            LayerShell.Window.margins.top: fromY
            // -1: counted from the real corner, whatever panels have reserved.
            LayerShell.Window.exclusionZone: -1
            LayerShell.Window.keyboardInteractivity: LayerShell.Window.KeyboardInteractivityNone

            // Painted, not built from items: Qt Quick's software renderer
            // puts items on whole logical pixels, a painter does not.
            Canvas {
                anchors.fill: parent

                // The corner of the screen, the centre of the rounding one
                // radius in from it, and the two points where the rounding
                // meets the edges: all in logical pixels of this window.
                readonly property real cornerX: mask.squareX + (mask.modelData.left ? 0 : mask.r)
                readonly property real cornerY: mask.squareY + (mask.modelData.top ? 0 : mask.r)
                readonly property real centreX: mask.squareX + (mask.modelData.left ? mask.r : 0)
                readonly property real centreY: mask.squareY + (mask.modelData.top ? mask.r : 0)

                onCornerXChanged: requestPaint()
                onCornerYChanged: requestPaint()
                onCentreXChanged: requestPaint()
                onCentreYChanged: requestPaint()
                onPaint: {
                    const ctx = getContext("2d")
                    ctx.reset()
                    ctx.fillStyle = root.colour
                    ctx.beginPath()
                    ctx.moveTo(cornerX, cornerY)
                    ctx.lineTo(centreX, cornerY)
                    ctx.arc(centreX, centreY, mask.r,
                            mask.modelData.top ? -Math.PI / 2 : Math.PI / 2,
                            mask.modelData.left ? Math.PI : 0,
                            mask.modelData.top === mask.modelData.left)
                    ctx.closePath()
                    ctx.fill()
                }
            }
        }
    }
}
