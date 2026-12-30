import QtQuick
import QtQuick.Controls

/**
 * Window of the editor.
 */

ApplicationWindow {
    id: root

    required property var backend

    title: `${backend.nodeLabel} - mrRoto`
    width: 1280
    height: 820
    minimumWidth: 760
    minimumHeight: 320
    visible: true

    // The dark colors of Meshroom.
    palette {
        window: "#323437"
        windowText: "#c8c8c8"
        base: "#212325"
        text: "#c8c8c8"
        button: "#3a3c3f"
        buttonText: "#c8c8c8"
        highlight: "#2a82da"
        highlightedText: "#ffffff"
        toolTipBase: "#212325"
        toolTipText: "#c8c8c8"
    }

    header: ViewBar {
        id: viewBar
        backend: root.backend
        viewport: view
    }

    Viewport {
        id: view
        anchors.fill: parent
        focus: true
        backend: root.backend
        mode: viewBar.mode
        exposure: viewBar.exposure
    }

    footer: FrameBar {
        backend: root.backend
    }
}
