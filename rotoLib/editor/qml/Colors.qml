pragma Singleton

import QtQuick

/**
 * Colors that several files use.
 */

QtObject {
    readonly property color text: "#c8c8c8"
    readonly property color brightText: "#ffffff"
    readonly property color active: "#2a6fb8"  // A button or a checkbox that is on.
    readonly property color key: "#5cc4ff"
    readonly property color missingMask: "#ff5c6c"
    readonly property color ready: "#4fb06a"  // For the playback.
    readonly property color updated: "#ff9a3c"

    readonly property var curves: ["#ff9384", "#9be8a5", "#d3b0ff"]  // Of x, y and the feather.

    /// Return the color of a shape, which depends on its operation.
    function shapeColor(operation) {
        return operation === "add" ? "#5cc4ff" : "#ffb340"
    }
}
