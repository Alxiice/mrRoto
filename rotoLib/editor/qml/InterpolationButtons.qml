pragma ComponentBehavior: Bound

import QtQuick

/**
 * Buttons that choose how the shape passes through a key.
 */

BarGroup {
    id: root

    /// Key of the shape, or null.
    required property var key

    signal chosen(string interpolation)

    enabled: key !== null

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
            onClicked: root.chosen(modelData.mode)
        }
    }
}
