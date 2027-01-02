pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls

/**
 * List of the shapes. The first one is at the bottom, as the next ones are applied over it.
 * Drag a shape to change its order: a copy of its row follows the mouse, and the other rows make
 * room where it will go. The shapes only change when it is dropped.
 * Double-click a shape to rename it.
 */

ListView {
    id: root

    required property var shapes

    readonly property int shapeCount: shapes.items.length
    readonly property int rowHeight: 32

    /// Position of the dragged shape in the list, or -1.
    property int grabbed: -1
    /// Position where it will go: the row below the middle of the copy. It is -1 without a drag.
    readonly property int target: {
        if (grabbed < 0)
            return -1
        // The rows go up from 0.
        const row = Math.floor(-(contentY + copy.y + rowHeight / 2) / rowHeight)
        return Math.max(0, Math.min(row, shapeCount - 1))
    }

    /// True while a box shows the name of the selected shape.
    property bool renaming: false
    readonly property int selectedShape: shapes.selected
    onSelectedShapeChanged: renaming = false  // The box disappears without losing the focus.

    /// Return how far a row moves to make room for the dragged shape.
    function getShift(index) {
        if (index > grabbed && index <= target)
            return rowHeight
        return index < grabbed && index >= target ? -rowHeight : 0
    }

    // A new model moves the list to the bottom, so its position is put back.
    onShapeCountChanged: {
        const position = contentY
        model = shapeCount
        contentY = position
    }

    // The settings make the list shorter when they open.
    onHeightChanged: positionViewAtIndex(currentIndex, ListView.Contain)

    verticalLayoutDirection: ListView.BottomToTop
    boundsBehavior: Flickable.StopAtBounds
    currentIndex: shapes.selected  // Scrolls to the selected shape.
    highlightMoveDuration: 0
    clip: true

    ScrollBar.vertical: ScrollBar {}

    delegate: ShapeRow {
        id: row

        required property int index

        width: root.width
        height: root.rowHeight
        shape: root.shapes.items[index]
        selected: root.shapes.selected === index
        renaming: root.renaming && selected
        opacity: index === root.grabbed ? 0 : 1  // Its copy is shown instead.
        onToggled: checked => root.shapes.setEnabled(index, checked)
        onRenamed: name => root.shapes.rename(name)
        onRenamingEnded: root.renaming = false

        transform: Translate {
            y: root.grabbed < 0 ? 0 : root.getShift(row.index)

            Behavior on y {
                // When the shape is dropped, the rows are already at their new places.
                enabled: mouseArea.pressedRow >= 0

                NumberAnimation {
                    duration: 120
                    easing.type: Easing.OutQuad
                }
            }
        }
    }

    // Place where the shape will go, below the rows.
    Rectangle {
        parent: root.contentItem
        y: -(root.target + 1) * root.rowHeight
        width: root.width
        height: root.rowHeight
        color: "#1a2a6fb8"
        border.color: Colors.active
        visible: root.grabbed >= 0
    }

    // It is below the rows, so that their checkboxes get their clicks. It moves with them.
    MouseArea {
        id: mouseArea

        /// Row under the mouse when the button went down, or -1 after a cancelled drag.
        property int pressedRow: -1
        property real start    // Height of the mouse in the list at this time.
        property real current  // The same now.
        property real grabOffset  // From the top of the row to the mouse.

        parent: root.contentItem
        y: -height
        width: root.width
        height: root.contentHeight
        preventStealing: true  // Otherwise, the list scrolls.
        cursorShape: root.grabbed >= 0 ? Qt.ClosedHandCursor : Qt.ArrowCursor
        onPressed: mouse => {
            forceActiveFocus()  // Takes the keyboard back from the text boxes.
            pressedRow = root.shapeCount - 1 - Math.floor(mouse.y / root.rowHeight)
            grabOffset = mouse.y % root.rowHeight
            start = current = mapToItem(root, 0, mouse.y).y
        }
        onPositionChanged: mouse => {
            current = mapToItem(root, 0, mouse.y).y
            const distance = Math.abs(current - start)
            if (pressedRow >= 0 && distance >= Application.styleHints.startDragDistance)
                root.grabbed = pressedRow
        }
        // A press does not select the shape, so that a cancelled drag changes nothing.
        onReleased: {
            const [row, index, newIndex] = [pressedRow, root.grabbed, root.target]
            cancel()
            if (index >= 0)
                root.shapes.moveInList(index, newIndex)
            else if (row >= 0)
                root.shapes.select(row)
        }
        onDoubleClicked: root.renaming = true  // The first click selected the shape.
        onCanceled: cancel()
        Keys.onEscapePressed: cancel()
        // While a shape is drawn, Esc is also a shortcut. The drag goes first.
        Keys.onShortcutOverride: event => event.accepted = root.grabbed >= 0
                                                           && event.key === Qt.Key_Escape

        /// Forget the current drag. The order matters: the first line stops the animations.
        function cancel() {
            pressedRow = -1
            root.grabbed = -1
        }
    }

    // Copy of the row of the dragged shape. It stays in the visible part of the list.
    Loader {
        id: copy
        objectName: "draggedRow"
        active: root.grabbed >= 0
        y: Math.max(0, Math.min(mouseArea.current - mouseArea.grabOffset,
                                root.height - root.rowHeight))
        width: root.width
        height: root.rowHeight
        sourceComponent: ShapeRow {
            shape: root.shapes.items[root.grabbed]
            color: palette.button
            border.color: Colors.active
        }
    }

    // Scrolls while the copy is held at the top or at the bottom of the list.
    FrameAnimation {
        /// -1 to scroll up, 1 to scroll down, or 0.
        readonly property int direction: {
            if (mouseArea.current < root.rowHeight / 2)
                return -1
            return mouseArea.current > root.height - root.rowHeight / 2 ? 1 : 0
        }

        running: root.grabbed >= 0 && direction !== 0
        onTriggered: {
            const position = root.contentY + direction * frameTime * 10 * root.rowHeight
            root.contentY = Math.max(-root.contentHeight, Math.min(position, -root.height))
        }
    }

    Connections {
        target: root.shapes

        /// The shapes may change during a drag, for example with an undo.
        function onDataChanged() {
            mouseArea.cancel()
        }
    }
}
