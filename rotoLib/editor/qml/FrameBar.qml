import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

/**
 * Bar with the current frame and the timeline.
 */

ToolBar {
    id: root

    required property var backend

    RowLayout {
        anchors.fill: parent
        spacing: 4

        BarButton {
            icon.source: "icons/previous.svg"
            description: "Previous frame"
            shortcut: "Left"
            onClicked: root.backend.moveFrame(-1)
        }

        BarButton {
            icon.source: "icons/next.svg"
            description: "Next frame"
            shortcut: "Right"
            onClicked: root.backend.moveFrame(1)
        }

        Label {
            text: root.backend.frame
            horizontalAlignment: Text.AlignHCenter
            Layout.preferredWidth: 54
        }

        Timeline {
            objectName: "timeline"
            frames: root.backend.frames
            frame: root.backend.frame
            onFrameChosen: frame => root.backend.showFrame(frame)
            Layout.fillWidth: true
        }
    }
}
