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
    property bool canLoseShapes: false  // True when the user accepts it.

    title: `${backend.nodeLabel} - mrRoto`
    width: 1280
    height: 820
    minimumWidth: viewBar.minimumWidth
    minimumHeight: 440
    visible: true

    onClosing: close => {
        close.accepted = canLoseShapes || !backend.isUnsaved
        if (!close.accepted)
            closeDialog.open()
    }

    /// Close the window without asking.
    function closeWithoutSaving() {
        canLoseShapes = true
        close()
    }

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
            frame: root.backend.frame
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
        onRejected: root.closeWithoutSaving()

        Label {
            width: parent.width
            wrapMode: Text.Wrap
            text: `${root.backend.blockReason}\n\nUndo the change in Meshroom to continue, or `
                + "close this window and click Edit Shapes again. Closing loses unsaved shapes."
        }
    }

    Dialog {
        id: closeDialog
        objectName: "closeDialog"
        anchors.centerIn: parent
        width: 440
        title: "Close without saving?"
        modal: true
        standardButtons: Dialog.Discard | Dialog.Cancel
        onDiscarded: root.closeWithoutSaving()

        Label {
            width: parent.width
            wrapMode: Text.Wrap
            text: "The last changes are not in the node of Meshroom. Closing loses them."
        }
    }
}
