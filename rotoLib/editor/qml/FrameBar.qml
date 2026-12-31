import QtQuick
import QtQuick.Layouts

/**
 * Bar with the playback, the keys of the selected shape, the current frame and the timeline.
 */

Bar {
    id: root

    required property var backend

    property bool playing: false
    readonly property var keyFrames: backend.shapes.keys.map(key => key.frame)
    readonly property bool onKey: keyFrames.includes(backend.frame)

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

    /// Go to the next key (1) or the previous one (-1). A key without an image is skipped.
    function moveToKey(direction) {
        const keys = keyFrames.filter(key => (key - backend.frame) * direction > 0
                                             && backend.frames.includes(key))
        if (keys.length > 0)
            choose(direction > 0 ? keys[0] : keys[keys.length - 1])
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

        BarGroup {
            BarButton {
                icon.source: "icons/previousKey.svg"
                description: "Previous key of the shape"
                shortcut: "Ctrl+Left"
                enabled: root.keyFrames.length > 0
                onClicked: root.moveToKey(-1)
            }

            BarButton {
                objectName: "keyButton"
                icon.source: "icons/key.svg"
                description: root.onKey ? "Delete the key" : "Set a key at this frame"
                shortcut: "K"
                highlighted: root.onKey
                // The only key of a shape cannot be deleted.
                enabled: root.keyFrames.length > (root.onKey ? 1 : 0)
                onClicked: root.backend.shapes.toggleKey(root.backend.frame)
            }

            BarButton {
                icon.source: "icons/nextKey.svg"
                description: "Next key of the shape"
                shortcut: "Ctrl+Right"
                enabled: root.keyFrames.length > 0
                onClicked: root.moveToKey(1)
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
            keyFrames: root.keyFrames
            onFrameChosen: frame => root.choose(frame)
            Layout.fillWidth: true
        }
    }
}
