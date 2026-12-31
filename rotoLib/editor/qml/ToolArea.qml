import QtQuick

/**
 * Left button of the mouse in the view: a click selects a shape, or a drag draws one.
 */

MouseArea {
    id: root

    required property var shapes
    required property int frame
    required property string tool

    /// Item whose coordinates are the pixels of the image.
    required property Item image

    property bool drawing: false
    property point start
    property point end
    readonly property rect box: Qt.rect(Math.min(start.x, end.x), Math.min(start.y, end.y),
                                        Math.abs(end.x - start.x), Math.abs(end.y - start.y))
    /// Outline of the shape being drawn, as an SVG path.
    readonly property string preview: drawing ? shapes.previewShape(tool, box) : ""

    signal drawn()

    cursorShape: tool === "Select" ? Qt.ArrowCursor : Qt.CrossCursor
    onToolChanged: drawing = false

    onPressed: mouse => {
        forceActiveFocus()  // Takes the keyboard back from the text boxes.
        start = end = mapToItem(image, mouse.x, mouse.y)
        if (tool === "Select")
            shapes.selectAt(start, frame)
        else
            drawing = true
    }
    onPositionChanged: mouse => end = mapToItem(image, mouse.x, mouse.y)
    onCanceled: drawing = false
    onReleased: {
        // A simple click draws nothing, and the tool stays active.
        if (drawing && box.width >= 1 && box.height >= 1) {
            shapes.addShape(tool, box, frame)
            drawn()
        }
        drawing = false
    }

    Shortcut {
        sequence: "Esc"
        enabled: root.drawing
        onActivated: root.drawing = false
    }
}
