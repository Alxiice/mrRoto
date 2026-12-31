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

                // The first shape is at the bottom, as the next ones are applied over it.
                ListView {
                    id: list
                    objectName: "shapeList"

                    readonly property int shapeCount: root.shapes.items.length

                    // A new model moves the list to the bottom, so its position is put back.
                    onShapeCountChanged: {
                        const position = contentY
                        model = shapeCount
                        contentY = position
                    }

                    // The settings of the selected shape make the list shorter when they open.
                    onHeightChanged: positionViewAtIndex(currentIndex, ListView.Contain)

                    verticalLayoutDirection: ListView.BottomToTop
                    boundsBehavior: Flickable.StopAtBounds
                    // Scrolls to the selected shape.
                    currentIndex: root.shapes.selected
                    highlightMoveDuration: 0
                    clip: true
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.preferredHeight: contentHeight
                    Layout.maximumHeight: contentHeight

                    ScrollBar.vertical: ScrollBar {}

                    delegate: ShapeRow {
                        required property int index

                        width: list.width
                        shape: root.shapes.items[index]
                        selected: root.shapes.selected === index
                        onClicked: root.shapes.select(index)
                        onToggled: checked => root.shapes.setEnabled(index, checked)
                    }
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
                                root.forceActiveFocus()  // The panel does not get this click.
                                root.shapes.select(-1)
                            }
                        }
                    }
                }
            }
        }

        GridLayout {
            columns: 2
            columnSpacing: 12
            rowSpacing: 8
            visible: root.shape !== null
            Layout.margins: 8

            Label {
                text: "Name"
            }

            TextBox {
                objectName: "nameBox"
                shown: root.shape?.name ?? ""
                onSubmitted: typed => root.shapes.rename(typed)
                Layout.fillWidth: true
            }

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
                Layout.row: 3
            }

            Label {
                text: "Key"
                Layout.row: 4
            }

            BarGroup {
                objectName: "interpolationGroup"
                enabled: root.key !== null
                Layout.column: 1
                Layout.row: 4

                Repeater {
                    model: [
                        { mode: "constant", description: "Constant: stay until the next key" },
                        { mode: "linear", description: "Linear: straight to the keys around" },
                        { mode: "smooth", description: "Smooth: follow the keys around" },
                        { mode: "bezier", description: "Bezier: like Smooth, until the curve "
                                                       + "view can edit its handles" }
                    ]

                    BarButton {
                        required property var modelData

                        icon.source: `icons/${modelData.mode}.svg`
                        description: modelData.description
                        highlighted: root.key?.interpolation === modelData.mode
                        onClicked: root.shapes.setInterpolation(root.frame, modelData.mode)
                    }
                }
            }
        }
    }
}
