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

    RowLayout {
        anchors.fill: parent
        spacing: 8

        BarGroup {
            Repeater {
                model: [
                    { mode: "Overlay", shortcut: "1", description: "Image with its mask" },
                    { mode: "Matte", shortcut: "2", description: "Mask only" },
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

        Label {
            text: root.backend.saveStatus
            horizontalAlignment: Text.AlignRight
            elide: Text.ElideRight
            Layout.fillWidth: true
        }

        BarButton {
            text: "Save to Meshroom"
            icon.source: "icons/save.svg"
            description: "Put the shapes in the node"
            shortcut: "Ctrl+S"
            onClicked: root.backend.save()
        }
    }
}
