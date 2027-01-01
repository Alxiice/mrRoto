pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

/**
 * Bar with the settings of the view, and the save button.
 */

Bar {
    id: root

    required property var backend
    required property Viewport viewport

    property string mode: "Overlay"
    readonly property alias gain: gainControl.value
    readonly property alias gamma: gammaControl.value

    /// Width that shows everything. It depends on the font.
    readonly property real minimumWidth: row.Layout.minimumWidth + leftPadding + rightPadding

    RowLayout {
        id: row
        anchors.fill: parent
        spacing: 8

        BarGroup {
            Repeater {
                model: [
                    { mode: "Overlay", shortcut: "1", description: "Image with its mask" },
                    { mode: "Matte", shortcut: "2", description: "Mask only" },
                    { mode: "Incoming", shortcut: "3", description: "Mask before the shapes" },
                    { mode: "Plate", shortcut: "4", description: "Image only" }
                ]

                BarButton {
                    required property var modelData

                    text: modelData.mode
                    description: modelData.description
                    shortcut: modelData.shortcut
                    highlighted: root.mode === modelData.mode
                    onClicked: root.mode = modelData.mode
                }
            }
        }

        BarGroup {
            BarButton {
                icon.source: "icons/minus.svg"
                description: "Zoom out"
                shortcut: "-"
                onClicked: root.viewport.zoomCenter(1 / root.viewport.zoomStep)
            }

            BarButton {
                objectName: "zoomButton"
                text: root.viewport.fitted ? "Fit" : `${Math.round(root.viewport.zoom * 100)}%`
                description: "Fit image"
                shortcut: "F"
                onClicked: root.viewport.fit()
                width: 56
            }

            BarButton {
                icon.source: "icons/plus.svg"
                description: "Zoom in"
                shortcut: "+"
                onClicked: root.viewport.zoomCenter(root.viewport.zoomStep)
            }
        }

        LevelControl {
            id: gainControl
            name: "Gain"
        }

        LevelControl {
            id: gammaControl
            name: "Gamma"
            minimum: 0.01
        }

        BarButton {
            objectName: "playbackButton"
            text: root.backend.playbackSize
            description: "Size of the images during the playback"
            leftPadding: 6  // All the bar must fit in a window of 1280 pixels.
            onClicked: playbackMenu.popup(this, 0, height)
            Layout.preferredWidth: 54  // It does not change with the text.

            Menu {
                id: playbackMenu
                objectName: "playbackMenu"

                Repeater {
                    model: root.backend.playbackSizes

                    MenuItem {
                        required property string modelData

                        text: `Play at ${modelData.toLowerCase()} size`
                        onTriggered: root.backend.setPlaybackSize(modelData)
                    }
                }
            }
        }

        PixelInfo {
            viewport: root.viewport
            Layout.leftMargin: 8
        }

        Label {
            text: root.backend.saveStatus
            horizontalAlignment: Text.AlignRight
            verticalAlignment: Text.AlignVCenter
            wrapMode: Text.Wrap  // Two lines, to leave room for the image controls.
            maximumLineCount: 2
            elide: Text.ElideRight
            Layout.fillWidth: true
            Layout.preferredWidth: 110
            Layout.minimumWidth: 110
            Layout.preferredHeight: 28
        }

        BarButton {
            objectName: "saveButton"
            text: "Save"
            icon.source: "icons/save.svg"
            description: "Put the shapes in the node of Meshroom"
            shortcut: "Ctrl+S"
            onClicked: {
                forceActiveFocus()  // With Ctrl+S, a text box would keep a name that is not saved.
                root.backend.save()
            }
        }
    }
}
