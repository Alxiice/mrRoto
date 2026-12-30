import QtQuick
import QtQuick.Layouts

/**
 * Bar with the playback, the current frame and the timeline.
 */

Bar {
    id: root

    required property var backend

    property bool playing: false

    /// Show a frame that the user has chosen, which stops the playback.
    function choose(frame) {
        playing = false
        backend.showFrame(frame)
    }

    /// Go to another image, which stops the playback.
    function move(offset) {
        playing = false
        backend.moveFrame(offset)
    }

    // Every image is shown, so large ones play slower than this.
    Timer {
        interval: 1000 / 24
        repeat: true
        running: root.playing && root.backend.blockReason === ""
        onTriggered: {
            if (root.backend.frame === timeline.lastFrame)
                root.backend.showFrame(timeline.firstFrame)
            else
                root.backend.moveFrame(1)
        }
    }

    RowLayout {
        anchors.fill: parent
        spacing: 10

        BarGroup {
            BarButton {
                icon.source: "icons/previous.svg"
                description: "Previous frame"
                shortcut: "Left"
                onClicked: root.move(-1)
            }

            BarButton {
                icon.source: root.playing ? "icons/pause.svg" : "icons/play.svg"
                description: root.playing ? "Stop" : "Play"
                shortcut: "Space"
                onClicked: root.playing = !root.playing
            }

            BarButton {
                icon.source: "icons/next.svg"
                description: "Next frame"
                shortcut: "Right"
                onClicked: root.move(1)
            }
        }

        NumberBox {
            objectName: "frameBox"
            value: root.backend.frame
            onEntered: value => root.choose(timeline.closestFrame(value))
            onActiveFocusChanged: if (activeFocus) root.playing = false
            Layout.preferredWidth: 60
        }

        Timeline {
            id: timeline
            objectName: "timeline"
            frames: root.backend.frames
            frame: root.backend.frame
            onFrameChosen: frame => root.choose(frame)
            Layout.fillWidth: true
        }
    }
}
