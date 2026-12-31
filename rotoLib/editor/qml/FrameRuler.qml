pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls

/**
 * Numbers of the visible frames, at the top of what belongs to these frames.
 * Click or drag to choose a frame. The wheel zooms, and the middle button moves.
 */

Item {
    id: root

    required property TimeView view

    /// Room beside the first and the last visible frame. It must hold half of their numbers.
    property real leftMargin: 24
    property real rightMargin: 24

    readonly property real frameWidth: (width - leftMargin - rightMargin) / view.length
    readonly property int labelStep: findLabelStep(60 / Math.max(frameWidth, 0.001))
    readonly property int firstLabel: Math.ceil(view.start / labelStep)
    readonly property int rulerHeight: 24

    signal frameChosen(int frame)

    /// Return the position of a frame.
    function toX(frame) {
        return leftMargin + (frame - view.start) * frameWidth
    }

    /// Return the frame at a position, which can be between two frames.
    function toFrame(x) {
        return view.start + (x - leftMargin) / frameWidth
    }

    /// Return the first round number that is not below another one: 1, 2, 5, 10, 20, 50...
    function findLabelStep(smallest) {
        const power = Math.pow(10, Math.max(Math.floor(Math.log10(smallest)), 0))
        return power * [1, 2, 5, 10].find(digit => digit * power >= smallest)
    }

    Repeater {
        // It does not read firstLabel, which can change after labelStep: the high numbers of some
        // sequences would then make thousands of labels.
        model: Math.floor(root.view.end / root.labelStep)
            - Math.ceil(root.view.start / root.labelStep) + 1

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
            const frame = root.view.closestFrame(root.toFrame(x))
            if (frame !== root.view.frame)
                root.frameChosen(frame)
        }
    }

    WheelHandler {
        acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
        onWheel: event => root.view.zoomAround(Math.pow(1.25, event.angleDelta.y / 120),
                                               root.toFrame(event.x))
    }

    DragHandler {
        acceptedButtons: Qt.MiddleButton
        target: null
        dragThreshold: 0
        onTranslationChanged: delta => root.view.moveTo(root.view.start - delta.x / root.frameWidth)
    }
}
