pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls

/**
 * Position and color of the pixel under the cursor.
 */

Row {
    id: root

    required property Viewport viewport

    readonly property var pixel: viewport.pixel
    readonly property bool hasColor: pixel.length === 3

    spacing: 4

    /// Return a channel of the pixel as the screen shows it. A mask has no sRGB curve.
    function toScreen(index) {
        const value = Math.max(0, Math.min(pixel[index], 1))
        if (viewport.matte)
            return value
        return value <= 0.0031308 ? value * 12.92 : 1.055 * Math.pow(value, 1 / 2.4) - 0.055
    }

    Name { text: "x" }
    Value {
        objectName: "xValue"
        text: root.viewport.hovered ? root.viewport.cursor.x : "--"
    }
    Name { text: "y" }
    Value {
        objectName: "yValue"
        text: root.viewport.hovered ? root.viewport.cursor.y : "--"
    }

    Rectangle {
        objectName: "swatch"
        width: 28
        height: 28
        radius: 4
        color: root.hasColor ? Qt.rgba(root.toScreen(0), root.toScreen(1), root.toScreen(2), 1)
                             : palette.base
    }

    Channel { objectName: "redValue"; index: 0; lineColor: "#e05050" }
    Channel { objectName: "greenValue"; index: 1; lineColor: "#50b050" }
    Channel { objectName: "blueValue"; index: 2; lineColor: "#5080e0" }

    component Name: Label {
        height: 28
        verticalAlignment: Text.AlignVCenter
    }

    component Value: Label {
        width: 42
        height: 28
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
        background: Rectangle {
            radius: 4
            color: palette.base
        }
    }

    component Channel: Value {
        id: channel

        required property int index
        required property color lineColor

        readonly property real value: root.hasColor ? root.pixel[index] : 0

        // Large values have fewer decimals, to fit in the box.
        text: root.hasColor ? value.toFixed(Math.abs(value) < 10 ? 3 : 1) : "--"

        Rectangle {
            y: parent.height - height
            width: parent.width
            height: 2
            color: channel.lineColor
        }
    }
}
