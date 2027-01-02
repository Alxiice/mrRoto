pragma ComponentBehavior: Bound

import QtCore
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

/**
 * Window of the editor.
 */

ApplicationWindow {
    id: root

    required property var backend

    readonly property real smallestHeight: 440 + statusBar.height  // With the timeline.
    property bool outlinesHidden: false
    /// True when the points of the selected shape cannot be seen. They stay selected during the
    /// playback, which only hides them for a moment.
    readonly property bool pointsHidden: outlinesHidden || toolPanel.tool !== "Select"
        || (!frameBar.playing && backend.points.length === 0)
    property int previousVisibility: Window.Windowed  // Before the full screen.
    property bool canLoseShapes: false  // True when the user accepts it.

    title: `${backend.nodeLabel} - mrRoto`
    width: 1280
    height: 820
    minimumWidth: viewBar.minimumWidth
    minimumHeight: smallestHeight + frameBar.smallestExtraHeight
    visible: true

    // Del must not delete points that the user cannot see. This selects the shape without them.
    // It waits for the end of the current change, which may already be one of the selection.
    onPointsHiddenChanged: {
        if (pointsHidden)
            Qt.callLater(() => backend.shapes.select(backend.shapes.selected))
    }

    onClosing: close => {
        close.accepted = canLoseShapes || !backend.isUnsaved
        if (!close.accepted)
            closeDialog.open()
    }

    /// Fill the screen with the window, or put it back as it was.
    function toggleFullScreen() {
        if (visibility === Window.FullScreen) {
            visibility = previousVisibility
        } else {
            previousVisibility = visibility
            showFullScreen()
        }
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

        ToolPanel {
            id: toolPanel
            objectName: "toolPanel"
            fullScreen: root.visibility === Window.FullScreen
            onFullScreenToggled: root.toggleFullScreen()
            Layout.fillHeight: true
        }

        // It only exists while it is open, so that a long history does not slow down the changes.
        Loader {
            active: toolPanel.historyVisible
            visible: active
            Layout.preferredWidth: 240
            Layout.fillHeight: true
            sourceComponent: HistoryPanel {
                objectName: "historyPanel"
                shapes: root.backend.shapes
            }
        }

        Viewport {
            id: view
            focus: true
            backend: root.backend
            mode: viewBar.mode
            gain: viewBar.gain
            gamma: viewBar.gamma
            outlinesVisible: !root.outlinesHidden && !frameBar.playing
            tool: toolPanel.tool
            otherPreview: frameBar.preview ?? shapePanel.featherPreview
            onDrawn: toolPanel.tool = "Select"
            Layout.fillWidth: true
            Layout.fillHeight: true
        }

        ShapePanel {
            id: shapePanel
            objectName: "shapePanel"
            shapes: root.backend.shapes
            frame: root.backend.frame
            feather: root.backend.feather
            softMasks: root.backend.isSoft
            onToolChosen: tool => toolPanel.tool = tool
            Layout.preferredWidth: 270
            Layout.fillHeight: true
        }
    }

    Connections {
        target: root.backend.shapes

        function onToolNeeded(tool) {
            toolPanel.tool = tool
        }
    }

    Shortcut {
        sequence: "H"
        onActivated: root.outlinesHidden = !root.outlinesHidden
    }

    footer: Column {
        FrameBar {
            id: frameBar
            backend: root.backend
            curvesVisible: toolPanel.curvesVisible
            shapeEditing: view.editing || shapePanel.featherPreview !== null
            spareHeight: root.height - root.smallestHeight
            width: parent.width
        }

        StatusBar {
            id: statusBar
            objectName: "statusBar"
            backend: root.backend
            width: parent.width
        }
    }

    // Kept for the next time the editor opens.
    Settings {
        property alias curvesHeight: frameBar.curvesHeight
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
                + "close this window and click Edit Shapes again. The history keeps the unsaved "
                + "shapes, but only for the same scene file and SfMData."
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
            text: "The last changes are not in the node of Meshroom. "
                + (root.backend.shapes.historyProblem ? "Closing loses them."
                    : "They stay in the history: open the editor again, then undo or redo.")
        }
    }
}
