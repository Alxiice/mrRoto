pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls

/**
 * Column of buttons, on the left of the image. One tool is always active.
 */

Pane {
    id: root

    property string tool: "Select"
    property bool historyVisible: false
    property bool curvesVisible: false  // Instead of the timeline.
    required property bool fullScreen

    signal fullScreenToggled()

    focusPolicy: Qt.ClickFocus  // Takes the keyboard back from the text boxes.
    padding: 6
    background: Rectangle {
        color: palette.window
    }

    Column {
        spacing: 4

        Repeater {
            model: [
                { tool: "Select", shortcut: "Q", description: "Move the shapes and their points" },
                { tool: "Bezier", shortcut: "B", description: "Draw a shape point by point" },
                { tool: "B-Spline", shortcut: "P", description: "Draw a smooth shape" },
                { tool: "Rectangle", shortcut: "R", description: "Draw a rectangle" },
                { tool: "Ellipse", shortcut: "E", description: "Draw an ellipse" }
            ]

            BarButton {
                required property var modelData

                icon.source: `icons/${modelData.tool.toLowerCase()}.svg`
                description: modelData.description
                shortcut: modelData.shortcut
                highlighted: root.tool === modelData.tool
                onClicked: root.tool = modelData.tool
            }
        }

        Separator {}

        // The key C goes to the other panel, so it belongs to the button that is off.
        BarButton {
            objectName: "keysButton"
            icon.source: "icons/keysPanel.svg"
            description: "Show the keys in the timeline"
            shortcut: highlighted ? "" : "C"
            highlighted: !root.curvesVisible
            onClicked: root.curvesVisible = false
        }

        BarButton {
            objectName: "curvesButton"
            icon.source: "icons/curvesPanel.svg"
            description: "Show the curves"
            shortcut: highlighted ? "" : "C"
            highlighted: root.curvesVisible
            onClicked: root.curvesVisible = true
        }

        Separator {}

        BarButton {
            objectName: "historyButton"
            icon.source: "icons/history.svg"
            description: "History of the changes"
            highlighted: root.historyVisible
            onClicked: root.historyVisible = !root.historyVisible
        }

        BarButton {
            icon.source: "icons/fullScreen.svg"
            description: "Full screen"
            shortcut: "F11"
            highlighted: root.fullScreen
            onClicked: root.fullScreenToggled()
        }
    }

    component Separator: Rectangle {
        width: parent?.width ?? 0
        height: 1
        color: "#55585c"
    }
}
