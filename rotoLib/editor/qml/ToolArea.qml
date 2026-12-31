import QtQuick

/**
 * Left button of the mouse in the view: selects and moves the shapes and their points, or draws a
 * shape.
 */

MouseArea {
    id: root

    required property var shapes
    required property int frame
    required property string tool
    required property bool pointsVisible

    /// Item whose coordinates are the pixels of the image.
    required property Item image

    /// What the button does while it is down: "draw", "click", then "move" if the mouse goes
    /// further, or nothing.
    property string action: ""
    /// Point or control point under the mouse when the button went down. See findHandle.
    property var handle: []
    property bool alone: false  // True to move a control point without the opposite one.
    property point start
    property point end
    readonly property point offset: Qt.point(end.x - start.x, end.y - start.y)
    readonly property rect box: Qt.rect(Math.min(start.x, end.x), Math.min(start.y, end.y),
                                        Math.abs(offset.x), Math.abs(offset.y))
    /// The shape being drawn or moved, or null: its outline as an SVG path, and its points.
    readonly property var preview: {
        if (action === "draw")
            return { path: shapes.previewShape(tool, box) }
        return action === "move" ? shapes.previewMove(handle, offset, frame, alone) : null
    }

    signal drawn()

    cursorShape: {
        if (action === "move")
            return Qt.SizeAllCursor
        return tool === "Select" ? Qt.ArrowCursor : Qt.CrossCursor
    }
    onToolChanged: action = ""

    /// Select what is under the mouse, which a drag can then move.
    function grab(extend) {
        action = "click"
        handle = pointsVisible ? shapes.findHandle(start, 8 / image.scale, frame) : []
        if (handle.length === 0) {
            // A Shift + click that misses the points must not lose the selected ones.
            if (extend) {
                action = ""
                return
            }
            // A drag can move the selected shape below the others. Only a click selects the top
            // one.
            if (!shapes.isSelectedUnder(start, frame))
                shapes.selectAt(start, frame)
        } else if (handle[1] === 0) {
            // A drag moves all the selected points. Only a click selects a single one of them.
            if (extend || !shapes.selectedPoints.includes(handle[0]))
                shapes.selectPoint(handle[0], extend)
            if (extend)
                action = ""
        }
    }

    onPressed: mouse => {
        forceActiveFocus()  // Takes the keyboard back from the text boxes.
        start = end = mapToItem(image, mouse.x, mouse.y)
        if (tool === "Select")
            grab(mouse.modifiers & Qt.ShiftModifier)
        else
            action = "draw"
    }
    onPositionChanged: mouse => {
        end = mapToItem(image, mouse.x, mouse.y)
        alone = mouse.modifiers & Qt.AltModifier
        // A click that shakes a little must not move the shape. Points need smaller moves.
        const smallest = handle.length > 0 ? 3 : Application.styleHints.startDragDistance
        if (action === "click" && shapes.selected >= 0
                && Math.hypot(offset.x, offset.y) * image.scale >= smallest)
            action = "move"
    }
    onCanceled: action = ""
    onReleased: {
        if (action === "click") {
            if (handle.length === 0)
                shapes.selectAt(start, frame)
            else if (handle[1] === 0)
                shapes.selectPoint(handle[0], false)
        } else if (action === "move") {
            shapes.move(handle, offset, frame, alone)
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
