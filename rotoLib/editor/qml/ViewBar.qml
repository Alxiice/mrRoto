pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

/**
 * Bar with the settings of the view, and the save button.
 */

ToolBar {
    id: root

    required property var backend
    required property Viewport viewport

    property string mode: "Overlay"
    readonly property real exposure: exposureBox.value / 10

    RowLayout {
        anchors.fill: parent
        spacing: 4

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

        ToolSeparator {}

        Label {
            text: "Exposure"
        }

        // SpinBox only handles integers: the value is in tenths of a stop.
        SpinBox {
            id: exposureBox
            objectName: "exposureBox"
            from: -200
            to: 200
            stepSize: 5
            editable: true
            validator: DoubleValidator {
                locale: exposureBox.locale.name
                bottom: -20
                top: 20
                decimals: 1
            }
            textFromValue: (value, locale) => (value / 10).toLocaleString(locale, "f", 1)
            valueFromText: (text, locale) => Math.round(Number.fromLocaleString(locale, text) * 10)
            // Give the keyboard back to the shortcuts.
            Keys.onReturnPressed: root.viewport.forceActiveFocus()
            Keys.onEnterPressed: root.viewport.forceActiveFocus()
        }

        ToolSeparator {}

        BarButton {
            icon.source: "icons/minus.svg"
            description: "Zoom out"
            shortcut: "-"
            onClicked: root.viewport.zoomCenter(1 / root.viewport.zoomStep)
        }

        Label {
            text: `${Math.round(root.viewport.zoom * 100)}%`
            horizontalAlignment: Text.AlignHCenter
            Layout.preferredWidth: 48
        }

        BarButton {
            icon.source: "icons/plus.svg"
            description: "Zoom in"
            shortcut: "+"
            onClicked: root.viewport.zoomCenter(root.viewport.zoomStep)
        }

        BarButton {
            icon.source: "icons/fit.svg"
            description: "Fit image"
            shortcut: "F"
            onClicked: root.viewport.fit()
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
