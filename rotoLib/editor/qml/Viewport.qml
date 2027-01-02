pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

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
    /// The shape while its keys, its curves or its feather are dragged, or null.
    required property var otherPreview

    /// The selected shape while it changes, or null: its outline as an SVG path, its points and
    /// its feather.
    readonly property var preview: toolArea.preview ?? otherPreview
    readonly property bool editing: toolArea.editing
    /// Only the Select tool uses the points.
    readonly property bool pointsVisible: outlinesVisible && tool === "Select"
    readonly property real zoom: content.scale
    readonly property real zoomStep: 1.25
    property bool fitted: true  // True until the user zooms or pans.

    readonly property bool matte: mode === "Matte" || mode === "Incoming"  // Without the image.
    property point mouse  // Position of the mouse in the view.
    /// Its position in the image. It is computed here because a zoom also changes it.
    readonly property point position: Qt.point((mouse.x - content.x) / content.scale,
                                               (mouse.y - content.y) / content.scale)
    /// Pixel under the cursor.
    readonly property point cursor: Qt.point(Math.floor(position.x), Math.floor(position.y))
    readonly property bool hovered: hover.hovered
        && cursor.x >= 0 && cursor.x < content.width
        && cursor.y >= 0 && cursor.y < content.height
    /// Its three linear values, or an empty list. The small copies do not have them.
    readonly property var pixel: hovered && (matte ? backend.isFullMask : backend.isFullImage)
        ? backend.getPixelAt(cursor.x, cursor.y, mode) : []

    /// True when a click would close the shape being drawn, on its first point.
    readonly property bool closing: hover.hovered && toolArea.action === ""
        && (backend.shapes.drawing.canClose ?? false)
        && backend.shapes.isOnFirstPoint(position, toolArea.radius)

    /// What the left button has grabbed, or would grab here. See findGrabbed.
    readonly property var highlighted: {
        if (toolArea.action !== "")
            return toolArea.grabbed
        // Reading the points and the selected ones here updates the result when they change.
        const exists = backend.points.length > 0 && backend.shapes.selectedPoints
        return hover.hovered && exists ? toolArea.findGrabbed(position)
                                       : { controlPoint: [], edge: {} }
    }

    signal drawn()

    color: "#16181a"
    clip: true

    onPreviewChanged: backend.previewMask(preview?.points ?? [], preview?.feather ?? 0)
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
            id: plate
            visible: root.backend.hasImage && !root.matte
            source: visible
                ? `image://roto/plate/${root.backend.imageVersion}/${root.gain}/${root.gamma}` : ""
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

                path: modelData.selected && root.preview ? root.preview.path : modelData.path
                lineColor: Colors.shapeColor(modelData.operation)
                selected: modelData.selected
                zoom: content.scale
            }
        }

        Outline {
            path: toolArea.drawnPath
            lineColor: "white"
            zoom: content.scale
            visible: path !== ""
        }

        // The edge under the mouse. It moves without changing its form.
        Outline {
            objectName: "highlightedEdge"
            x: toolArea.action === "move" ? toolArea.offset.x : 0
            y: toolArea.action === "move" ? toolArea.offset.y : 0
            path: root.highlighted.edge.path ?? ""
            lineColor: "white"
            selected: true
            zoom: content.scale
            visible: root.pointsVisible && path !== ""
        }

        ShapePoints {
            points: root.preview?.points ?? root.backend.points
            selectedPoints: root.backend.shapes.selectedPoints
            color: Colors.shapeColor(root.backend.shapes.items[root.backend.shapes.selected]
                                     ?.operation)
            zoom: content.scale
            highlighted: root.highlighted.controlPoint
            visible: root.pointsVisible
        }

        // Ring around the first point, when a click would close the shape there.
        Rectangle {
            readonly property var firstPoint: root.backend.shapes.drawing.points?.[0] ?? [0, 0]

            objectName: "closingRing"
            x: firstPoint[0] - width / 2
            y: firstPoint[1] - height / 2
            width: 17  // Just around the square of the point.
            height: 17
            radius: width / 2
            scale: 1 / content.scale
            color: "#8016181a"  // The ring stays visible on a white image.
            border.color: "white"
            border.width: 2
            visible: root.closing
        }

        // The shape being drawn. The control points are those of its last point.
        ShapePoints {
            points: root.backend.shapes.drawing.points ?? []
            selectedPoints: [points.length - 1]
            closed: false
            color: Colors.shapeColor("add")
            zoom: content.scale
        }
    }

    component Layer: Image {
        anchors.fill: parent  // A small copy is enlarged to the size of the image.
        cache: false
        mipmap: true
        // Pixels stay sharp when they are enlarged.
        smooth: content.scale * content.width < implicitWidth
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

    Column {
        x: 10
        y: 10
        spacing: 6

        Label {
            objectName: "message"
            text: [root.backend.shapes.historyProblem, root.backend.message]
                .filter(Boolean).join("\n")
            visible: text !== ""
            padding: 8
            width: Math.min(implicitWidth, root.width - 20)
            wrapMode: Text.Wrap
            color: "white"
            background: MessageBackground {}
        }

        // It keeps the clicks beside the button, which would change the shapes.
        Pane {
            objectName: "noMasksMessage"
            visible: root.backend.hasNoMasks
            padding: 8
            width: Math.min(implicitWidth, root.width - 20)
            background: MessageBackground {}

            RowLayout {
                anchors.fill: parent
                spacing: 12

                Label {
                    text: "No incoming masks found. Compute them in Meshroom or check their names, "
                        + "then reload them."
                    wrapMode: Text.Wrap
                    color: "white"
                    Layout.fillWidth: true
                }

                BarButton {
                    objectName: "reloadButton"
                    text: "Reload Masks"
                    description: "Look for the incoming masks again"
                    onClicked: root.backend.reloadMasks()
                }
            }
        }
    }

    Label {
        objectName: "quality"
        anchors.left: parent.left
        anchors.bottom: parent.bottom
        anchors.margins: 10
        text: root.backend.quality
        visible: plate.visible
        padding: 4
        background: MessageBackground {}
    }

    component MessageBackground: Rectangle {
        color: "#d216181a"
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
