pragma ComponentBehavior: Bound

import QtQuick

/**
 * Timeline of the visible frames, with the range of the selected shape and a diamond on each of its
 * keys. The line below is green for the frames that are ready for the playback, and orange for those
 * whose mask will be drawn again.
 * Drag a key to change its frame. A click goes to its frame.
 */

FrameRuler {
    id: root

    required property var shapes
    property var keyFrames: []
    required property var readyFrames
    required property var updatedFrames
    /// The shape while a key is dragged, or null. See previewKeyMove.
    readonly property var preview: mouseArea.preview
    readonly property bool grabbing: mouseArea.grabbed !== null  // A key.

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

        // It cuts the range at the edges of the visible frames.
        Item {
            anchors.fill: parent
            clip: true

            Rectangle {
                readonly property var shape: root.shapes.items[root.shapes.selected] ?? null

                objectName: "rangeBand"
                x: root.toX(shape?.firstFrame ?? 0) - bar.x - root.markReach
                width: root.toX(shape?.lastFrame ?? 0) - bar.x + root.markReach - x
                height: parent.height
                color: Colors.shapeColor(shape?.operation)
                opacity: 0.28  // The keys stay easy to see.
                visible: shape !== null
            }
        }

        Repeater {
            // With a number, the diamonds are not created again when the keys change.
            model: root.keyFrames.length

            Rectangle {
                required property int index
                readonly property int key: root.keyFrames[index] ?? 0
                readonly property bool dragged: mouseArea.dragging && key === mouseArea.grabbed
                readonly property int frame: dragged ? root.preview?.key ?? key : key

                x: root.toX(frame) - bar.x - width / 2
                y: (parent.height - height) / 2
                width: 9
                height: 9
                rotation: 45
                antialiasing: true
                color: dragged ? "white" : Colors.key
                visible: root.view.contains(frame)

                HoverHandler {
                    cursorShape: Qt.SizeHorCursor
                }
            }
        }

        Rectangle {
            objectName: "playhead"
            x: root.toX(root.view.frame) - bar.x - 1
            width: 2
            height: 22
            color: "white"
            visible: root.view.contains(root.view.frame)
        }

        // Outside the keys, the mouse goes to the ruler, which chooses a frame.
        MouseArea {
            id: mouseArea

            /// Frame of the key under the mouse when the button went down, or null.
            property var grabbed: null
            /// True when the mouse has moved far enough from there.
            property bool dragging: false
            property real start
            property int offset  // Distance from there, in frames.
            readonly property var preview: dragging
                ? root.shapes.previewKeyMove(grabbed, grabbed + offset, 0, 0, root.view.frame)
                : null

            anchors.fill: parent
            onPressed: mouse => {
                grabbed = findKey(mouse.x)
                mouse.accepted = grabbed !== null
                if (!mouse.accepted)
                    return
                forceActiveFocus()  // Takes the keyboard back from the text boxes.
                start = mouse.x
            }
            onPositionChanged: mouse => {
                offset = Math.round((mouse.x - start) / root.frameWidth)
                // A click that shakes a little must not move the key.
                if (grabbed !== null && Math.abs(mouse.x - start) >= 3)
                    dragging = true
            }
            onReleased: {
                if (dragging)
                    root.shapes.moveKey(grabbed, grabbed + offset, 0, 0)
                else if (grabbed !== null)
                    root.frameChosen(root.view.closestFrame(grabbed))
                cancel()
            }
            onCanceled: cancel()

            /// Return the closest visible key under the mouse, or null.
            function findKey(x) {
                const distance = key => Math.abs(root.toX(key) - bar.x - x)
                return root.keyFrames
                    .filter(key => root.view.contains(key) && distance(key) <= 6)
                    .sort((first, second) => distance(first) - distance(second))[0] ?? null
            }

            /// Forget the current drag.
            function cancel() {
                dragging = false
                grabbed = null
            }
        }
    }

    FrameMarks {
        name: "readyFrames"
        ruler: root
        groups: root.readyFrames
        color: Colors.ready
        lineBottom: root.height
    }

    FrameMarks {
        name: "updatedFrames"
        ruler: root
        groups: root.updatedFrames
        color: Colors.updated
        lineBottom: root.height
    }

    Connections {
        target: root.shapes

        /// The key may be deleted during a drag, or another shape selected.
        function onSelectionChanged() {
            mouseArea.cancel()
        }
    }

    Shortcut {
        sequence: "Esc"
        enabled: mouseArea.dragging
        onActivated: mouseArea.cancel()
    }
}
