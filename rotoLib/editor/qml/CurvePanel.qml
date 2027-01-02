import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

/**
 * Curves of the selected points, below the buttons that change their keys.
 */

ColumnLayout {
    id: root

    required property var shapes
    required property TimeView view
    required property var visibleCurves

    /// The shape while a key is dragged, or null. See previewKeyMove.
    readonly property var preview: graph.preview
    readonly property bool grabbing: graph.grabbing
    /// Key of the shape at the current frame, or null.
    readonly property var keyHere: shapes.keys.find(key => key.frame === view.frame) ?? null

    signal frameChosen(int frame)

    spacing: 4

    RowLayout {
        spacing: 10

        Label {
            objectName: "selectedKeyLabel"
            text: graph.selectedKey
                ? `Key at ${graph.preview?.key ?? graph.selectedKey.frame}` : "No key selected"
            Layout.preferredWidth: 100
        }

        InterpolationButtons {
            objectName: "curveInterpolationGroup"
            key: graph.selectedKey
            onChosen: mode => root.shapes.setInterpolation(graph.selectedKey.frame, mode)
        }

        BarButton {
            objectName: "addKeyButton"
            text: "Add Key"
            icon.source: "icons/plus.svg"
            description: "Add a key at the current frame"
            enabled: root.shapes.keys.length > 0 && !root.keyHere
            onClicked: graph.addKey(root.view.frame)
        }

        BarButton {
            objectName: "deleteKeyButton"
            text: "Delete Key"
            icon.source: "icons/delete.svg"
            description: "Delete the selected key"
            // The only key of a shape cannot be deleted.
            enabled: graph.selectedKey !== null && root.shapes.keys.length > 1
            onClicked: root.shapes.toggleKey(graph.selectedKey.frame)
        }
    }

    CurveGraph {
        id: graph
        objectName: "curveGraph"
        shapes: root.shapes
        view: root.view
        visibleCurves: root.visibleCurves
        onFrameChosen: frame => root.frameChosen(frame)
        Layout.fillWidth: true
        Layout.fillHeight: true
    }
}
