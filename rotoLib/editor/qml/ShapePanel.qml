import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

/**
 * Panel for the shapes, on the right of the image.
 */

Pane {
    id: root

    signal testShapesAsked()

    focusPolicy: Qt.ClickFocus  // Takes the keyboard back from the text boxes.
    padding: 0
    background: Rectangle {
        color: palette.window
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        RowLayout {
            spacing: 4
            Layout.margins: 8

            Label {
                text: "Shapes"
                font.bold: true
                Layout.fillWidth: true
                Layout.preferredHeight: 28
                verticalAlignment: Text.AlignVCenter
            }

            BarButton {
                objectName: "testShapesButton"
                text: "Create Shapes"
                icon.source: "icons/plus.svg"
                description: "Add 20 shapes, to test the editor"
                onClicked: root.testShapesAsked()
            }
        }

        Rectangle {
            color: palette.base
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 100

            ColumnLayout {
                anchors.fill: parent
                spacing: 0

                Label {
                    text: "Incoming mask"
                    verticalAlignment: Text.AlignVCenter
                    Layout.leftMargin: 10
                    Layout.preferredHeight: 32
                }

                Item {
                    objectName: "emptyArea"
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                }
            }
        }
    }
}
