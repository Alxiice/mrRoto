pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

/**
 * Panel with the list of the shapes, and the settings of the selected one.
 */

Pane {
    id: root

    required property var shapes
    required property int frame
    required property real feather  // Of the selected shape, at this frame.
    required property bool softMasks  // False if the node writes masks without feather.

    /// The selected shape while its feather is dragged, or null. See previewFeather.
    readonly property alias featherPreview: featherSlider.preview

    /// False to leave more room for the list.
    property bool settingsOpen: false

    signal toolChosen(string tool)

    /// Settings of the selected shape, or null.
    readonly property var shape: shapes.items[shapes.selected] ?? null
    /// Its key at the current frame, or null.
    readonly property var key: shapes.keys.find(key => key.frame === frame) ?? null

    Shortcut {
        sequence: "I"
        onActivated: root.shapes.setFirstFrame(root.frame)
    }

    Shortcut {
        sequence: "O"
        onActivated: root.shapes.setLastFrame(root.frame)
    }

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

            BarButton {
                objectName: "newShapeButton"
                text: "New Shape"
                icon.source: "icons/plus.svg"
                description: "Choose what to draw on the image"
                onClicked: newShapeMenu.popup(this, 0, height)

                Menu {
                    id: newShapeMenu
                    objectName: "newShapeMenu"

                    MenuItem {
                        text: "Bezier"
                        icon.source: "icons/bezier.svg"
                        onTriggered: root.toolChosen("Bezier")
                    }

                    MenuItem {
                        text: "B-Spline"
                        icon.source: "icons/b-spline.svg"
                        onTriggered: root.toolChosen("B-Spline")
                    }

                    MenuItem {
                        text: "Rectangle"
                        icon.source: "icons/rectangle.svg"
                        onTriggered: root.toolChosen("Rectangle")
                    }

                    MenuItem {
                        text: "Ellipse"
                        icon.source: "icons/ellipse.svg"
                        onTriggered: root.toolChosen("Ellipse")
                    }
                }
            }

            Item {
                Layout.fillWidth: true
            }

            BarButton {
                objectName: "undoButton"
                icon.source: "icons/undo.svg"
                description: "Undo"
                shortcut: "Ctrl+Z"
                enabled: root.shapes.canUndo
                onClicked: root.shapes.undo()
            }

            BarButton {
                objectName: "redoButton"
                icon.source: "icons/redo.svg"
                description: "Redo"
                shortcut: "Ctrl+Shift+Z"
                enabled: root.shapes.canRedo
                onClicked: root.shapes.redo()
            }

            BarButton {
                objectName: "duplicateButton"
                icon.source: "icons/duplicate.svg"
                description: "Duplicate the shape"
                shortcut: "Ctrl+D"
                enabled: root.shape !== null
                onClicked: root.shapes.duplicateSelected()
            }

            BarButton {
                objectName: "deleteButton"
                icon.source: "icons/delete.svg"
                description: root.shapes.selectedPoints.length > 0
                    ? "Delete the selected points" : "Delete the shape"
                shortcut: "Del"
                enabled: root.shape !== null
                onClicked: root.shapes.deleteSelected()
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

                ShapeList {
                    objectName: "shapeList"
                    shapes: root.shapes
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.preferredHeight: contentHeight
                    Layout.maximumHeight: contentHeight
                }

                PanelCheckBox {
                    objectName: "incomingBox"
                    text: "Incoming mask"
                    checked: root.shapes.useIncomingMask
                    onToggled: root.shapes.setUseIncomingMask(checked)
                    Layout.leftMargin: 4
                    Layout.preferredHeight: 32
                }

                Item {
                    objectName: "emptyArea"
                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    TapHandler {
                        onPressedChanged: {
                            if (pressed) {
                                // Not the panel: it would give the focus back to its text box.
                                parent.forceActiveFocus()
                                root.shapes.select(-1)
                            }
                        }
                    }
                }
            }
        }

        BarButton {
            objectName: "settingsButton"
            text: "Settings"
            icon.source: root.settingsOpen ? "icons/hide.svg" : "icons/show.svg"
            description: root.settingsOpen ? "Hide the settings of the shape"
                                           : "Show the settings of the shape"
            onClicked: root.settingsOpen = !root.settingsOpen
            Layout.margins: 8
        }

        // Only their button opens them. If selecting a shape did it, the rows would move between the
        // two clicks of a double-click.
        Item {
            objectName: "settings"

            property real shownHeight: root.settingsOpen ? settingsGrid.implicitHeight + 8 : 0

            clip: true
            visible: shownHeight > 0
            Layout.fillWidth: true
            Layout.preferredHeight: shownHeight

            Behavior on shownHeight {
                NumberAnimation {
                    duration: 150
                    easing.type: Easing.OutQuad
                }
            }

            GridLayout {
                id: settingsGrid
                columns: 2
                columnSpacing: 12
                rowSpacing: 8
                enabled: root.shape !== null
                opacity: enabled ? 1 : 0.4
                x: 8
                width: parent.width - 16

                Label {
                    text: "Operation"
                }

                BarGroup {
                    BarButton {
                        objectName: "addButton"
                        text: "+ Add"
                        description: "Keep what is inside the shape"
                        highlighted: root.shape?.operation === "add"
                        onClicked: root.shapes.setOperation("add")
                    }

                    BarButton {
                        objectName: "subtractButton"
                        text: "- Subtract"
                        description: "Remove what is inside the shape"
                        highlighted: root.shape?.operation === "subtract"
                        onClicked: root.shapes.setOperation("subtract")
                    }
                }

                Label {
                    text: "Frames"
                }

                RowLayout {
                    spacing: 6

                    NumberBox {
                        objectName: "firstFrameBox"
                        value: root.shape?.firstFrame ?? 0
                        description: "First frame of the shape. I uses the current frame."
                        onEntered: value => root.shapes.setFirstFrame(value)
                        Layout.preferredWidth: 60
                    }

                    Label {
                        text: "to"
                    }

                    NumberBox {
                        objectName: "lastFrameBox"
                        value: root.shape?.lastFrame ?? 0
                        description: "Last frame of the shape. O uses the current frame."
                        onEntered: value => root.shapes.setLastFrame(value)
                        Layout.preferredWidth: 60
                    }
                }

                PanelCheckBox {
                    objectName: "allFramesBox"
                    text: "All frames"
                    checked: root.shape?.allFrames ?? true
                    leftPadding: 0
                    onToggled: root.shapes.setAllFrames(checked)
                    Layout.column: 1
                    Layout.row: 2
                }

                Label {
                    text: "Feather"
                    Layout.row: 3
                }

                RowLayout {
                    spacing: 6
                    Layout.column: 1
                    Layout.row: 3

                    BarSlider {
                        id: featherSlider
                        objectName: "featherSlider"

                        property var preview: null

                        origin: 0
                        to: 60
                        stepSize: 0.5
                        value: root.feather
                        onMoved: preview = root.shapes.previewFeather(value, root.frame)
                        onPressedChanged: {
                            if (!pressed && preview) {
                                root.shapes.setFeather(value, root.frame)
                                preview = null
                            }
                        }
                        Layout.fillWidth: true
                    }

                    NumberBox {
                        objectName: "featherBox"
                        value: featherSlider.preview?.feather ?? root.feather
                        decimals: 1
                        description: "Width of the soft edge, in pixels. It sets a key of the "
                            + "feather at this frame."
                        onEntered: value => root.shapes.setFeather(
                            Math.max(0, Math.min(value, 500)), root.frame)
                        Layout.preferredWidth: 60
                    }
                }

                Label {
                    objectName: "featherNote"
                    text: "Only soft masks show the feather. See Output Type in the node."
                    visible: !root.softMasks && root.feather > 0
                    wrapMode: Text.Wrap
                    font.pixelSize: 11
                    Layout.fillWidth: true
                    Layout.preferredWidth: 0  // The text does not widen the column.
                    Layout.column: 1
                    Layout.row: 4
                }

                Label {
                    text: "Key"
                    Layout.row: 5
                }

                InterpolationButtons {
                    objectName: "interpolationGroup"
                    key: root.key
                    onChosen: mode => root.shapes.setInterpolation(root.frame, mode)
                    Layout.column: 1
                    Layout.row: 5
                }
            }
        }
    }
}
