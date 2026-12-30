pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls

/**
 * View of the image and its mask, with zoom and pan.
 */

Rectangle {
    id: root

    required property var backend
    required property string mode
    required property real gain
    required property real gamma

    readonly property real zoom: content.scale
    readonly property real zoomStep: 1.25
    property bool fitted: true  // True until the user zooms or pans.

    color: "#16181a"
    clip: true

    onWidthChanged: if (fitted) fit()
    onHeightChanged: if (fitted) fit()

    /// Show the whole image, in the center.
    function fit() {
        content.scale = Math.min(width / content.width, height / content.height)
        content.x = (width - content.width * content.scale) / 2
        content.y = (height - content.height * content.scale) / 2
        fitted = true
    }

    /// Zoom around a point of the view, which does not move.
    function zoomAround(factor, x, y) {
        const scale = Math.max(0.01, Math.min(content.scale * factor, 64))
        content.x = x - (x - content.x) * scale / content.scale
        content.y = y - (y - content.y) * scale / content.scale
        content.scale = scale
        fitted = false
    }

    function zoomCenter(factor) {
        zoomAround(factor, width / 2, height / 2)
    }

    // The coordinates inside this item are the pixels of the image.
    Item {
        id: content
        objectName: "content"
        width: root.backend.imageSize.width
        height: root.backend.imageSize.height
        transformOrigin: Item.TopLeft

        Layer {
            visible: root.backend.hasImage && root.mode !== "Matte"
            source: visible
                ? `image://roto/plate/${root.backend.frame}/${root.gain}/${root.gamma}` : ""
        }

        Layer {
            readonly property string kind: root.mode === "Matte" ? "matte" : "tint"

            visible: root.backend.hasMask && root.mode !== "Plate"
            source: visible ? `image://roto/${kind}/${root.backend.frame}` : ""
        }
    }

    component Layer: Image {
        cache: false
        mipmap: true
        smooth: content.scale < 1  // Pixels stay sharp when they are enlarged.
    }

    Label {
        objectName: "message"
        text: root.backend.message
        visible: text !== ""
        padding: 8
        width: Math.min(implicitWidth, root.width - 20)
        x: 10
        y: 10
        wrapMode: Text.Wrap
        color: "white"
        background: Rectangle {
            color: "#d216181a"
        }
    }

    WheelHandler {
        acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
        onWheel: event => root.zoomAround(Math.pow(root.zoomStep, event.angleDelta.y / 120),
                                          event.x, event.y)
    }

    DragHandler {
        acceptedButtons: Qt.MiddleButton
        target: content
        dragThreshold: 0
        onActiveChanged: root.fitted = false
    }

    TapHandler {
        onPressedChanged: if (pressed) root.forceActiveFocus()
    }
}
