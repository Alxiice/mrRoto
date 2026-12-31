pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

/**
 * Names of the curves, with their values at the current frame. The checkboxes choose which ones
 * are visible.
 */

ColumnLayout {
    id: root

    required property var shapes
    /// Average x and y of the selected points at the current frame, or an empty list.
    required property var position
    /// Whether each curve is visible.
    required property var visibleCurves

    signal visibleCurvesChosen(var visibleCurves)

    spacing: 0

    Label {
        objectName: "curvesTitle"
        text: {
            const shape = root.shapes.items[root.shapes.selected]
            if (!shape)
                return "No shape"
            const count = root.shapes.selectedPoints.length
            if (count === 0)
                return `${shape.name}: whole shape`
            return `${shape.name}: ${count} point${count > 1 ? "s" : ""}`
        }
        textFormat: Text.PlainText
        elide: Text.ElideMiddle
        font.bold: true
        Layout.fillWidth: true
        Layout.preferredWidth: 0  // A long name does not take the room of the graph.
        Layout.topMargin: 6
        Layout.bottomMargin: 2
    }

    Repeater {
        model: ["Position X", "Position Y"]

        RowLayout {
            id: row

            required property int index
            required property string modelData

            spacing: 6

            PanelCheckBox {
                objectName: `curveBox${row.index}`
                checked: root.visibleCurves[row.index]
                leftPadding: 0
                onToggled: root.visibleCurvesChosen(
                    root.visibleCurves.map((shown, i) => i === row.index ? checked : shown))
                ToolTip.text: "Show this curve"
                ToolTip.visible: hovered
                ToolTip.delay: 500
            }

            Rectangle {
                implicitWidth: 14
                implicitHeight: 3
                color: Colors.curves[row.index]
            }

            BarButton {
                objectName: `curveName${row.index}`
                text: row.modelData
                description: "Show only this curve"
                flat: true
                onClicked: root.visibleCurvesChosen(
                    root.visibleCurves.map((_, i) => i === row.index))
            }

            Label {
                objectName: `curveValue${row.index}`
                text: root.position.length > 0 ? `${root.position[row.index].toFixed(1)} px` : ""
                horizontalAlignment: Text.AlignRight
                Layout.fillWidth: true
            }
        }
    }

    Item {
        Layout.fillHeight: true
    }
}
