pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

/**
 * Panel with all the changes of the shapes. A click on one goes back to it, or forward.
 */

Pane {
    id: root

    required property var shapes

    focusPolicy: Qt.ClickFocus  // Takes the keyboard back from the text boxes.
    padding: 0
    background: Rectangle {
        color: palette.window
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        Label {
            text: "History"
            font.bold: true
            Layout.margins: 10
        }

        // The last change is at the bottom, where the list opens.
        ListView {
            id: list
            objectName: "historyList"

            readonly property var names: root.shapes.historyNames

            // A new model moves the list to the top, so its position is put back.
            onNamesChanged: {
                const position = contentY
                model = names
                contentY = position
                showCurrent()
            }

            // When the panel opens, the rows only follow the height a moment later.
            onHeightChanged: Qt.callLater(showCurrent)

            /// Scroll to the current change, if it is not visible.
            function showCurrent() {
                positionViewAtIndex(root.shapes.historyIndex, ListView.Contain)
            }

            boundsBehavior: Flickable.StopAtBounds
            clip: true
            Layout.fillWidth: true
            Layout.fillHeight: true

            ScrollBar.vertical: ScrollBar {}

            delegate: Rectangle {
                id: row

                required property int index
                required property string modelData
                readonly property bool isCurrent: index === root.shapes.historyIndex

                width: list.width
                height: 26
                color: {
                    if (isCurrent)
                        return "#2a4a6b"
                    return hover.hovered ? "#3a3c3f" : palette.base
                }

                Label {
                    anchors.fill: parent
                    leftPadding: 10
                    rightPadding: 14  // Leaves room for the scroll bar.
                    verticalAlignment: Text.AlignVCenter
                    text: row.modelData
                    textFormat: Text.PlainText
                    elide: Text.ElideMiddle  // Shows the shape and what was done to it.
                    // The changes that were undone.
                    opacity: row.index > root.shapes.historyIndex ? 0.45 : 1
                }

                HoverHandler {
                    id: hover
                }

                TapHandler {
                    onTapped: {
                        root.forceActiveFocus()
                        root.shapes.goToChange(row.index)
                    }
                }
            }
        }
    }
}
