import QtQuick
import QtQuick.Controls

/**
 * Mouse in the view. The left button selects and moves the shapes and their points, or draws a
 * shape. The right button opens the menu of the points.
 */

MouseArea {
    id: root

    required property var shapes
    required property int frame
    required property string tool
    required property bool pointsVisible

    /// Item whose coordinates are the pixels of the image.
    required property Item image

    /// Distance where a point or an outline can still be clicked, in pixels of the image.
    readonly property real radius: 8 / image.scale

    /// True for the tools that draw a shape point by point, and not in a box.
    readonly property bool drawsPoints: tool === "Bezier" || tool === "B-Spline"
    /// True between the first point of such a shape and its end. The button can be up.
    readonly property bool drawing: drawnCount > 0
    readonly property int drawnCount: shapes.drawing.points?.length ?? 0
    /// True while the left button is used on the shapes, or a shape is drawn point by point.
    readonly property bool editing: action !== "" || drawing

    /// What the left button does while it is down: "draw" a box, "curve" a new point, "click", then
    /// "move" if the mouse goes further, or nothing.
    property string action: ""
    /// What was under the mouse when the button went down. See findGrabbed.
    property var grabbed: ({ controlPoint: [], edge: {} })
    /// What a drag moves, for the functions of the shapes. An edge moves like its two points.
    readonly property var controlPoint: grabbed.edge.points ? [grabbed.edge.points[0], 0]
                                                            : grabbed.controlPoint
    property bool alone: false  // True to move a control point without the opposite one.
    property point start
    property point end
    readonly property point offset: Qt.point(end.x - start.x, end.y - start.y)
    readonly property rect box: Qt.rect(Math.min(start.x, end.x), Math.min(start.y, end.y),
                                        Math.abs(offset.x), Math.abs(offset.y))
    /// The selected shape while it is moved, or null: its outline as an SVG path, and its points.
    readonly property var preview: action === "move"
        ? shapes.previewMove(controlPoint, offset, frame, alone) : null
    /// Outline of the shape being drawn, as an SVG path.
    readonly property string drawnPath: action === "draw" ? shapes.previewShape(tool, box)
                                                          : shapes.drawing.path ?? ""

    signal drawn()

    acceptedButtons: Qt.LeftButton | Qt.RightButton
    cursorShape: {
        if (action === "move")
            return Qt.SizeAllCursor
        return tool === "Select" ? Qt.ArrowCursor : Qt.CrossCursor
    }
    onToolChanged: cancel()
    onDrawnCountChanged: action = ""  // Undo may remove the point that a drag curves.

    /// Forget the shape being drawn, or the current move.
    function cancel() {
        action = ""
        shapes.cancelDrawing()
    }

    /// Return the point or the control point that the mouse can grab. See findControlPoint.
    function findControlPoint(position) {
        return pointsVisible ? shapes.findControlPoint(position, radius, frame) : []
    }

    /// Return what the mouse can grab: a point or a control point, or an edge if there is none.
    /// Without an edge, a drag moves the whole shape. See findControlPoint and findEdge.
    function findGrabbed(position) {
        const point = findControlPoint(position)
        const canBeEdge = pointsVisible && point.length === 0
        return {
            controlPoint: point,
            edge: canBeEdge ? shapes.findEdge(position, radius, frame) : {}
        }
    }

    /// Select what is under the mouse, which a drag can then move.
    function grab(extend) {
        action = "click"
        grabbed = findGrabbed(start)
        if (controlPoint.length === 0) {
            // A Shift + click that misses the points must not lose the selected ones.
            if (extend) {
                action = ""
                return
            }
            // A drag can move the selected shape below the others. Only a click selects the top
            // one.
            if (!shapes.isSelectedUnder(start, frame))
                shapes.selectAt(start, frame)
        } else if (controlPoint[1] === 0) {
            // A drag moves all the selected points. Only a click selects the grabbed ones alone.
            const points = getGrabbedPoints()
            if (extend || !points.every(index => shapes.selectedPoints.includes(index)))
                shapes.selectPoints(points, extend)
            if (extend)
                action = ""
        }
    }

    /// Return the point that the button grabbed, or the two points of the edge.
    function getGrabbedPoints() {
        return grabbed.edge.points ?? [controlPoint[0]]
    }

    /// Add a point to the shape, which a drag can then curve on a bezier one, or close the shape.
    function drawPoint() {
        if (shapes.isOnFirstPoint(start, radius)) {
            closeDrawing()
        } else {
            shapes.drawPoint(start, radius, tool)
            if (tool === "Bezier")
                action = "curve"
        }
    }

    /// Close the shape being drawn. This does nothing if it has too few points.
    function closeDrawing() {
        if (shapes.closeDrawing(frame))
            drawn()
    }

    /// Open the menu of the selected points, if there is one of the points at this position.
    function openMenu(position) {
        const under = findControlPoint(position)
        if (under.length === 0)
            return
        if (!shapes.selectedPoints.includes(under[0]))
            shapes.selectPoints([under[0]], false)
        pointMenu.points = shapes.describePoints(frame)
        pointMenu.popup()
    }

    onPressed: mouse => {
        if (action !== "")  // The other button is already down.
            return
        forceActiveFocus()  // Takes the keyboard back from the text boxes.
        start = end = mapToItem(image, mouse.x, mouse.y)
        if (mouse.button === Qt.RightButton)
            openMenu(start)
        else if (tool === "Select")
            grab(mouse.modifiers & Qt.ShiftModifier)
        else if (drawsPoints)
            drawPoint()
        else
            action = "draw"
    }
    onPositionChanged: mouse => {
        end = mapToItem(image, mouse.x, mouse.y)
        alone = mouse.modifiers & Qt.AltModifier
        // A click that shakes a little must not move the shape. Points need smaller moves.
        const distance = Math.hypot(offset.x, offset.y) * image.scale
        const smallest = controlPoint.length > 0 ? 3 : Application.styleHints.startDragDistance
        if (action === "click" && shapes.selected >= 0 && distance >= smallest)
            action = "move"
        else if (action === "curve" && drawing && distance >= 3)
            shapes.curveDrawnPoint(offset)
    }
    onCanceled: action = ""
    onReleased: mouse => {
        if (mouse.button !== Qt.LeftButton)
            return
        if (action === "click") {
            if (controlPoint.length === 0)
                shapes.selectAt(start, frame)
            else if (controlPoint[1] === 0)
                shapes.selectPoints(getGrabbedPoints(), false)
        } else if (action === "move") {
            shapes.move(controlPoint, offset, frame, alone)
        } else if (action === "draw" && box.width >= 1 && box.height >= 1) {
            // A simple click draws nothing, and the tool stays active.
            shapes.addShape(tool, box, frame)
            drawn()
        }
        action = ""
    }
    onDoubleClicked: mouse => {
        // The first click selects the edge, which may show a control point under the mouse.
        if (mouse.button === Qt.LeftButton && pointsVisible && grabbed.controlPoint[1] !== 0)
            shapes.addPointAt(start, radius, frame)
    }

    Menu {
        id: pointMenu
        objectName: "pointMenu"

        /// What the selected points are. See describePoints.
        property var points: ({})

        PointMenuItem {
            text: "Add control points"
            visible: pointMenu.points.hasCorners ?? false
            onTriggered: root.shapes.addControlPoints(root.frame)
        }

        PointMenuItem {
            text: "Remove control points"
            visible: pointMenu.points.hasSmooth ?? false
            onTriggered: root.shapes.removeControlPoints()
        }

        PointMenuItem {
            text: root.shapes.selectedPoints.length > 1 ? "Delete points" : "Delete point"
            onTriggered: root.shapes.deleteSelected()
        }
    }

    component PointMenuItem: MenuItem {
        height: visible ? implicitHeight : 0  // A hidden item would leave a gap.
    }

    Connections {
        target: root.shapes

        /// The selected shape may be deleted during a drag.
        function onDataChanged() {
            root.action = ""
        }

        /// The points are no longer selected if they are hidden during a drag.
        function onSelectionChanged() {
            if (root.controlPoint.length > 0 && root.shapes.selectedPoints.length === 0)
                root.action = ""
        }
    }

    Shortcut {
        sequence: "Esc"
        enabled: root.action !== "" || root.drawing
        onActivated: root.cancel()
    }

    Shortcut {
        sequences: ["Return", "Enter"]
        enabled: root.drawing
        onActivated: root.closeDrawing()
    }
}
