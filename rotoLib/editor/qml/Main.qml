import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

/**
 * Window of the editor.
 */

ApplicationWindow {
    id: root

    required property var backend

    property string tool: "Select"
    property bool outlinesHidden: false

    title: `${backend.nodeLabel} - mrRoto`
    width: 1280
    height: 820
    minimumWidth: viewBar.minimumWidth
    minimumHeight: 440
    visible: true

    // The dark colors of Meshroom.
    palette {
        window: "#323437"
        windowText: Colors.text
        base: "#212325"
        text: Colors.text
        button: "#3a3c3f"
        buttonText: Colors.text
        highlight: "#2a82da"
        highlightedText: Colors.brightText
        toolTipBase: "#212325"
        toolTipText: Colors.text
    }

    header: ViewBar {
        id: viewBar
        backend: root.backend
        viewport: view
    }

    RowLayout {
        anchors.fill: parent
        spacing: 0

        Viewport {
            id: view
            focus: true
            backend: root.backend
            mode: viewBar.mode
            gain: viewBar.gain
            gamma: viewBar.gamma
            outlinesVisible: !root.outlinesHidden && !frameBar.playing
            tool: root.tool
            onDrawn: root.tool = "Select"
            Layout.fillWidth: true
            Layout.fillHeight: true
        }

        ShapePanel {
            objectName: "shapePanel"
            shapes: root.backend.shapes
            onTestShapesAsked: root.backend.shapes.addTestShapes(root.backend.imageSize,
                                                                 root.backend.frame)
            Layout.preferredWidth: 270
            Layout.fillHeight: true
        }
    }

    Shortcut {
        sequence: "R"
        onActivated: root.tool = root.tool === "Rectangle" ? "Select" : "Rectangle"
    }

    Shortcut {
        sequence: "H"
        onActivated: root.outlinesHidden = !root.outlinesHidden
    }

    footer: FrameBar {
        id: frameBar
        backend: root.backend
    }

    // A modal dialog also blocks the shortcuts of the window.
    Dialog {
        objectName: "blockDialog"
        anchors.centerIn: parent
        width: 440
        title: "The editor is blocked"
        modal: true
        closePolicy: Popup.NoAutoClose
        visible: root.backend.blockReason !== ""
        standardButtons: Dialog.Close
        onRejected: root.close()

        Label {
            width: parent.width
            wrapMode: Text.Wrap
            text: `${root.backend.blockReason}\n\nUndo the change in Meshroom to continue, or `
                + "close this window and click Edit Shapes again. Closing loses unsaved shapes."
        }
    }
}
