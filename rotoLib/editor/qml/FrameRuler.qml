pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls

/**
 * Numbers of the frames that have an image, at the top of what belongs to these frames.
 * Click or drag to choose a frame.
 */

Item {
    id: root

    required property var frames
    required property int frame

    /// Room beside the first and the last frame. It must hold half of their numbers.
    property real leftMargin: 24
    property real rightMargin: 24

    readonly property int firstFrame: frames[0]
    readonly property int lastFrame: frames[frames.length - 1]
    readonly property real frameWidth: (width - leftMargin - rightMargin)
        / Math.max(lastFrame - firstFrame, 1)
    readonly property int labelStep: findLabelStep(60 / Math.max(frameWidth, 0.001))
    readonly property int firstLabel: Math.ceil(firstFrame / labelStep)
    readonly property int rulerHeight: 24

    signal frameChosen(int frame)

    /// Return the position of a frame.
    function toX(frame) {
        return leftMargin + (frame - firstFrame) * frameWidth
    }

    /// Return the frame with an image that is the closest to a number.
    function closestFrame(number) {
        return frames.reduce((best, frame) =>
            Math.abs(frame - number) < Math.abs(best - number) ? frame : best)
    }

    /// Return the first round number that is not below another one: 1, 2, 5, 10, 20, 50...
    function findLabelStep(smallest) {
        const power = Math.pow(10, Math.max(Math.floor(Math.log10(smallest)), 0))
        return power * [1, 2, 5, 10].find(digit => digit * power >= smallest)
    }

    Repeater {
        // It does not read firstLabel, which can change after labelStep: the high numbers of some
        // sequences would then make thousands of labels.
        model: Math.floor(root.lastFrame / root.labelStep)
            - Math.ceil(root.firstFrame / root.labelStep) + 1

        Label {
            required property int index
            readonly property int frame: (root.firstLabel + index) * root.labelStep

            text: frame
            x: root.toX(frame) - width / 2

            Rectangle {
                anchors.horizontalCenter: parent.horizontalCenter
                y: 18
                width: 1
                height: 5
                color: parent.color
            }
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
            const frame = root.closestFrame(root.firstFrame
                                            + (x - root.leftMargin) / root.frameWidth)
            if (frame !== root.frame)
                root.frameChosen(frame)
        }
    }
}
