pragma ComponentBehavior: Bound

import QtQuick

/**
 * Timeline of the visible frames, with a diamond on each key of the selected shape.
 */

FrameRuler {
    id: root

    property var keyFrames: []

    implicitHeight: 48

    Rectangle {
        id: bar
        objectName: "bar"
        x: root.leftMargin
        y: root.rulerHeight
        width: root.width - root.leftMargin - root.rightMargin
        height: 20
        radius: 4
        color: palette.base

        Repeater {
            model: root.keyFrames.filter(key => root.view.contains(key))

            Rectangle {
                required property int modelData

                x: root.toX(modelData) - bar.x - width / 2
                y: (parent.height - height) / 2
                width: 9
                height: 9
                rotation: 45
                antialiasing: true
                color: Colors.key
            }
        }

        Rectangle {
            objectName: "playhead"
            x: root.toX(root.view.frame) - bar.x - 1
            y: -8
            width: 2
            height: 30
            color: "white"
            visible: root.view.contains(root.view.frame)
        }
    }
}
