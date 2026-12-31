pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls

/**
 * View of the image, its mask and the shapes, with zoom and pan.
 */

Rectangle {
    id: root

    required property var backend
    required property string mode
    required property real gain
    required property real gamma
    required property bool outlinesVisible
    required property string tool
    /// The shape while its keys or its curves are dragged, or null.
    required property var keyPreview

    /// The shape being drawn or moved, or null: its outline as an SVG path, and its points.
    readonly property var preview: toolArea.preview ?? keyPreview
    /// Only the Select tool uses the points.
    readonly property bool pointsVisible: outlinesVisible && tool === "Select"
    readonly property real zoom: content.scale
    readonly property real zoomStep: 1.25
    property bool fitted: true  // True until the user zooms or pans.

    readonly property bool matte: mode === "Matte" || mode === "Incoming"  // Without the image.
    property point mouse  // Position of the mouse in the view.
    /// Pixel under the cursor. It is computed here because a zoom also changes it.
    readonly property point cursor: Qt.point(
        Math.floor((mouse.x - content.x) / content.scale),
        Math.floor((mouse.y - content.y) / content.scale))
    readonly property bool hovered: hover.hovered
        && cursor.x >= 0 && cursor.x < content.width
        && cursor.y >= 0 && cursor.y < content.height
    /// Its three linear values, or an empty list.
    /// Reading the version of the mask updates the values when the mask changes.
    readonly property var pixel: hovered && (matte ? backend.maskVersion > 0 : backend.hasImage)
        ? backend.getPixelAt(cursor.x, cursor.y, mode) : []

    signal drawn()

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
            visible: root.backend.hasImage && !root.matte
            source: visible
                ? `image://roto/plate/${root.backend.frame}/${root.gain}/${root.gamma}` : ""
        }

        Layer {
            readonly property string kind: root.matte ? root.mode.toLowerCase() : "tint"

            visible: root.mode !== "Plate"
            source: visible ? `image://roto/${kind}/${root.backend.maskVersion}` : ""
        }

        Repeater {
            model: root.outlinesVisible ? root.backend.outlines : []

            Outline {
                required property var modelData

                path: modelData.path
                lineColor: Colors.shapeColor(modelData.operation)
                selected: modelData.selected
                zoom: content.scale
            }
        }

        Outline {
            path: root.preview?.path ?? ""
            lineColor: "white"
            zoom: content.scale
            visible: path !== ""
        }

        ShapePoints {
            points: root.preview?.points ?? root.backend.points
            selectedPoints: root.backend.shapes.selectedPoints
            color: Colors.shapeColor(root.backend.shapes.items[root.backend.shapes.selected]
                                     ?.operation)
            zoom: content.scale
            visible: root.pointsVisible
        }

        // The shape being drawn. The control points are those of its last point.
        ShapePoints {
            points: root.backend.shapes.drawing.points ?? []
            selectedPoints: [points.length - 1]
            color: Colors.shapeColor("add")
            zoom: content.scale
        }
    }

    component Layer: Image {
        cache: false
        mipmap: true
        smooth: content.scale < 1  // Pixels stay sharp when they are enlarged.
    }

    ToolArea {
        id: toolArea
        anchors.fill: parent
        shapes: root.backend.shapes
        frame: root.backend.frame
        tool: root.tool
        pointsVisible: root.pointsVisible
        image: content
        onDrawn: root.drawn()
        // HoverHandler does not follow the mouse during a drag.
        onPositionChanged: mouse => root.mouse = Qt.point(mouse.x, mouse.y)
    }

    Label {
        objectName: "message"
        text: [root.backend.shapes.historyProblem, root.backend.message].filter(Boolean).join("\n")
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

    HoverHandler {
        id: hover
        onPointChanged: root.mouse = point.position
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
        // HoverHandler does not follow the mouse during a drag.
        onCentroidChanged: if (active) root.mouse = centroid.position
    }
}
