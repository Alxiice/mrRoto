pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls

/**
 * Timeline of the frames that have an image, with a diamond on each key of the selected shape.
 * Click or drag to choose a frame.
 */

Item {
    id: root

    required property var frames
    required property int frame
    property var keyFrames: []

    readonly property int firstFrame: frames[0]
    readonly property int lastFrame: frames[frames.length - 1]
    readonly property real frameWidth: bar.width / Math.max(lastFrame - firstFrame, 1)
    readonly property int labelStep: findLabelStep()
    readonly property int firstLabel: Math.ceil(firstFrame / labelStep)

    signal frameChosen(int frame)

    implicitHeight: 48

    /// Return the position of a frame in the bar.
    function toX(frame) {
        return (frame - firstFrame) * frameWidth
    }

    /// Return the frame with an image that is the closest to a number.
    function closestFrame(number) {
        return frames.reduce((best, frame) =>
            Math.abs(frame - number) < Math.abs(best - number) ? frame : best)
    }

    /// Return the number of frames between two labels: 1, 2, 5, 10, 20, 50...
    function findLabelStep() {
        const smallest = 60 / Math.max(frameWidth, 0.001)  // Labels need 60 pixels.
        const power = Math.pow(10, Math.max(Math.floor(Math.log10(smallest)), 0))
        return power * [1, 2, 5, 10].find(digit => digit * power >= smallest)
    }

    Rectangle {
        id: bar
        objectName: "bar"
        // The margins leave room for half of the first and last labels.
        x: 24
        y: 24
        width: root.width - 48
        height: 20
        radius: 4
        color: palette.base

        Repeater {
            model: Math.floor(root.lastFrame / root.labelStep) - root.firstLabel + 1

            Label {
                required property int index
                readonly property int frame: (root.firstLabel + index) * root.labelStep

                text: frame
                x: root.toX(frame) - width / 2
                y: -24

                Rectangle {
                    anchors.horizontalCenter: parent.horizontalCenter
                    y: 18
                    width: 1
                    height: 5
                    color: parent.color
                }
            }
        }

        Repeater {
            // The sequence may have changed since the keys were set.
            model: root.keyFrames.filter(key => key >= root.firstFrame && key <= root.lastFrame)

            Rectangle {
                required property int modelData

                x: root.toX(modelData) - width / 2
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
            x: root.toX(root.frame) - 1
            y: -8
            width: 2
            height: 30
            color: "white"
        }
    }

    MouseArea {
        anchors.fill: parent
        onPressed: mouse => {
            forceActiveFocus()  // Takes the keyboard back from the text boxes.
            choose(mouse.x)
        }
        onPositionChanged: mouse => choose(mouse.x)

        function choose(x) {
            const frame = root.closestFrame(root.firstFrame + (x - bar.x) / root.frameWidth)
            if (frame !== root.frame)
                root.frameChosen(frame)
        }
    }
}
