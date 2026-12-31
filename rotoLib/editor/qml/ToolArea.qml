import QtQuick

/**
 * Left button of the mouse in the view: selects and moves the shapes, or draws one.
 */

MouseArea {
    id: root

    required property var shapes
    required property int frame
    required property string tool

    /// Item whose coordinates are the pixels of the image.
    required property Item image

    /// What the button does while it is down: "draw", "click", then "move" if the mouse goes
    /// further, or nothing.
    property string action: ""
    property point start
    property point end
    readonly property point offset: Qt.point(end.x - start.x, end.y - start.y)
    readonly property rect box: Qt.rect(Math.min(start.x, end.x), Math.min(start.y, end.y),
                                        Math.abs(offset.x), Math.abs(offset.y))
    /// Outline of the shape being drawn or moved, as an SVG path.
    readonly property string preview: {
        if (action === "draw")
            return shapes.previewShape(tool, box)
        return action === "move" ? shapes.previewMove(offset, frame) : ""
    }

    signal drawn()

    cursorShape: {
        if (action === "move")
            return Qt.SizeAllCursor
        return tool === "Select" ? Qt.ArrowCursor : Qt.CrossCursor
    }
    onToolChanged: action = ""

    onPressed: mouse => {
        forceActiveFocus()  // Takes the keyboard back from the text boxes.
        start = end = mapToItem(image, mouse.x, mouse.y)
        action = tool === "Select" ? "click" : "draw"
        // A drag can move the selected shape below the others. Only a click selects the top one.
        if (action === "click" && !shapes.isSelectedUnder(start, frame))
            shapes.selectAt(start, frame)
    }
    onPositionChanged: mouse => {
        end = mapToItem(image, mouse.x, mouse.y)
        // A click that shakes a little must not move the shape.
        const distance = Math.hypot(offset.x, offset.y) * image.scale
        if (action === "click" && shapes.selected >= 0
                && distance >= Application.styleHints.startDragDistance)
            action = "move"
    }
    onCanceled: action = ""
    onReleased: {
        if (action === "click") {
            shapes.selectAt(start, frame)
        } else if (action === "move") {
            shapes.moveSelected(offset, frame)
        } else if (action === "draw" && box.width >= 1 && box.height >= 1) {
            // A simple click draws nothing, and the tool stays active.
            shapes.addShape(tool, box, frame)
            drawn()
        }
        action = ""
    }

    Connections {
        target: root.shapes

        /// The selected shape may be deleted during a drag.
        function onDataChanged() {
            root.action = ""
        }
    }

    Shortcut {
        sequence: "Esc"
        enabled: root.action !== ""
        onActivated: root.action = ""
    }
}
