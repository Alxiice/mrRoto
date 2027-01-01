pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls

/**
 * List of the shapes. The first one is at the bottom, as the next ones are applied over it.
 */

ListView {
    id: root

    required property var shapes

    readonly property int shapeCount: shapes.items.length

    // A new model moves the list to the bottom, so its position is put back.
    onShapeCountChanged: {
        const position = contentY
        model = shapeCount
        contentY = position
    }

    // The settings of the selected shape make the list shorter when they open.
    onHeightChanged: positionViewAtIndex(currentIndex, ListView.Contain)

    verticalLayoutDirection: ListView.BottomToTop
    boundsBehavior: Flickable.StopAtBounds
    currentIndex: shapes.selected  // Scrolls to the selected shape.
    highlightMoveDuration: 0
    clip: true

    ScrollBar.vertical: ScrollBar {}

    delegate: ShapeRow {
        required property int index

        width: root.width
        shape: root.shapes.items[index]
        selected: root.shapes.selected === index
        onClicked: root.shapes.select(index)
        onToggled: checked => root.shapes.setEnabled(index, checked)
    }
}
