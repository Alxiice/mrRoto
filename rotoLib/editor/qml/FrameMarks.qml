pragma ComponentBehavior: Bound

import QtQuick

/**
 * Thin line over groups of frames, in what shows the numbers of the frames.
 */

Repeater {
    id: root

    required property string name  // Object name of the lines.
    required property FrameRuler ruler
    /// First and last frame of each group.
    required property var groups
    required property color color
    required property real lineBottom

    model: groups

    Rectangle {
        required property var modelData
        // The visible part of the group.
        readonly property real first: Math.max(modelData[0], root.ruler.view.start)
        readonly property real last: Math.min(modelData[1], root.ruler.view.end)

        objectName: root.name
        x: root.ruler.toX(first) - root.ruler.markReach
        y: root.lineBottom - height
        width: (last - first) * root.ruler.frameWidth + 2 * root.ruler.markReach
        height: 3
        color: root.color
        visible: first <= last
    }
}
