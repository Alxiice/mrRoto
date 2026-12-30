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
    property real exposure: 0  // In stops.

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

        BarButton {
            objectName: "exposureButton"
            text: "Exposure"
            description: "Reset the exposure"
            flat: true
            onClicked: root.exposure = 0
            Layout.leftMargin: 12
        }

        // The box accepts values that the slider cannot reach.
        BarSlider {
            objectName: "exposureSlider"
            from: -6
            to: 6
            stepSize: 0.1
            value: root.exposure
            onMoved: root.exposure = Math.round(value * 10) / 10
        }

        NumberBox {
            objectName: "exposureBox"
            value: root.exposure
            decimals: 2
            onEntered: value => root.exposure = Math.max(-20, Math.min(value, 20))
            Layout.preferredWidth: 56
        }

        BarGroup {
            Layout.leftMargin: 12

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
