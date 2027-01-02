pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts

/**
 * Bar with the playback, the keys of the selected shape and the current frame, then the timeline
 * or the curves.
 */

Bar {
    id: root

    required property var backend

    required property bool curvesVisible  // Instead of the timeline.
    required property bool shapeEditing  // True while the mouse edits the shapes elsewhere.
    /// Height that the window has above its smallest height with the timeline.
    required property int spareHeight

    focusPolicy: Qt.ClickFocus  // Takes the keyboard back from the text boxes.

    property bool playing: false
    onPlayingChanged: backend.setPlaying(playing)
    /// True while the mouse edits the shapes, or their keys. The editor cannot play meanwhile.
    readonly property bool editing: shapeEditing
        || ((curvesLoader.item as CurvePanel)?.grabbing ?? timeline.grabbing)
    onEditingChanged: if (editing) playing = false
    property var visibleCurves: [true, true, false]
    property int curvesHeight: 220  // The one that the user chose.
    readonly property int smallestCurvesHeight: 150
    /// Height that the curves need above the height of the timeline.
    readonly property int smallestExtraHeight: curvesVisible
        ? smallestCurvesHeight - timeline.implicitHeight : 0
    /// The shape while its keys or its curves are dragged, or null: its outline, its points
    /// and its feather.
    readonly property var preview: (curvesLoader.item as CurvePanel)?.preview ?? timeline.preview
    readonly property var keyFrames: backend.shapes.keys.map(key => key.frame)
    /// The first key of a shape without feather is not one that the user has set.
    readonly property var featherFrames: {
        const keys = backend.shapes.featherKeys
        return keys.length === 1 && backend.feather === 0 ? [] : keys.map(key => key.frame)
    }
    readonly property bool onKey: keyFrames.includes(backend.frame)

    /// Return the closest height of the curves that fits in the window.
    function fitCurvesHeight(height) {
        return Math.max(smallestCurvesHeight,
                        Math.min(height, spareHeight + timeline.implicitHeight))
    }

    /// Show a frame that the user has chosen, which stops the playback.
    function choose(frame) {
        backend.showFrame(frame)  // First, as it is faster during the playback.
        playing = false
    }

    /// Go to another image, which stops the playback.
    function move(offset) {
        backend.moveFrame(offset)  // First, as in choose.
        playing = false
    }

    /// Go to the next key (1) or the previous one (-1). A key without an image is skipped.
    function moveToKey(direction) {
        const keys = keyFrames.filter(key => (key - backend.frame) * direction > 0
                                             && backend.frames.includes(key))
        if (keys.length > 0)
            choose(direction > 0 ? keys[0] : keys[keys.length - 1])
    }

    Connections {
        target: root.backend.shapes

        /// The buttons and the shortcuts that change the shapes also stop the playback.
        function onDataChanged() {
            root.playing = false
        }
    }

    // The timeline and the curves share it, so both show the same frames.
    TimeView {
        id: timeView
        objectName: "timeView"
        frames: root.backend.frames
        frame: root.backend.frame
        missingMasks: root.backend.missingMasks
    }

    // Dragging the top of the bar resizes the curves.
    MouseArea {
        objectName: "curvesResizer"

        /// Position in the window where the height of the curves would be zero.
        property real zero

        parent: root  // Outside the layout of the content.
        visible: root.curvesVisible
        width: root.width
        height: root.topPadding
        cursorShape: Qt.SplitVCursor
        onPressed: mouse => {
            forceActiveFocus()  // Takes the keyboard back from the text boxes.
            zero = toWindow(mouse.y) + root.fitCurvesHeight(root.curvesHeight)
        }
        onPositionChanged: mouse =>
            root.curvesHeight = root.fitCurvesHeight(zero - toWindow(mouse.y))

        /// The bar moves with the mouse, but the window does not.
        function toWindow(y) {
            return mapToItem(null, 0, y).y
        }

        Rectangle {
            anchors.centerIn: parent
            width: 44
            height: 2
            color: "#777c82"
        }
    }

    // The time chooses the image, so the speed is always right. Those that are late are skipped.
    FrameAnimation {
        property int firstIndex
        property real startTime

        running: root.playing && root.backend.blockReason === ""
        onRunningChanged: {
            firstIndex = root.backend.frames.indexOf(root.backend.frame)
            startTime = Date.now()
        }
        onTriggered: {
            const frames = root.backend.frames
            const count = Math.floor((Date.now() - startTime) * 24 / 1000)
            const frame = frames[(firstIndex + count) % frames.length]
            if (frame !== root.backend.frame)
                root.backend.showFrame(frame)
        }
    }

    RowLayout {
        anchors.fill: parent
        spacing: 10

        ColumnLayout {
            Layout.fillWidth: false
            spacing: 0

            RowLayout {
                spacing: 10

                BarGroup {
                    BarButton {
                        icon.source: "icons/previous.svg"
                        description: "Previous frame"
                        shortcut: "Left"
                        onClicked: root.move(-1)
                    }

                    BarButton {
                        icon.source: root.playing ? "icons/pause.svg" : "icons/play.svg"
                        description: root.playing ? "Stop" : "Play"
                        shortcut: "Space"
                        enabled: !root.editing
                        onClicked: root.playing = !root.playing
                    }

                    BarButton {
                        icon.source: "icons/next.svg"
                        description: "Next frame"
                        shortcut: "Right"
                        onClicked: root.move(1)
                    }
                }

                BarGroup {
                    BarButton {
                        icon.source: "icons/previousKey.svg"
                        description: "Previous key of the shape"
                        shortcut: "Ctrl+Left"
                        enabled: root.keyFrames.length > 0
                        onClicked: root.moveToKey(-1)
                    }

                    BarButton {
                        objectName: "keyButton"
                        icon.source: "icons/key.svg"
                        description: root.onKey ? "Delete the key" : "Set a key at this frame"
                        shortcut: "K"
                        highlighted: root.onKey
                        // The only key of a shape cannot be deleted.
                        enabled: root.keyFrames.length > (root.onKey ? 1 : 0)
                        onClicked: root.backend.shapes.toggleKey(root.backend.frame)
                    }

                    BarButton {
                        icon.source: "icons/nextKey.svg"
                        description: "Next key of the shape"
                        shortcut: "Ctrl+Right"
                        enabled: root.keyFrames.length > 0
                        onClicked: root.moveToKey(1)
                    }
                }

                NumberBox {
                    objectName: "frameBox"
                    value: root.backend.frame
                    onEntered: value => root.choose(timeView.closestFrame(value))
                    onActiveFocusChanged: if (activeFocus) root.playing = false
                    Layout.preferredWidth: 60
                }
            }

            // The curves only exist while they are visible, so that they never slow down the rest.
            Loader {
                active: root.curvesVisible
                visible: active
                sourceComponent: CurveList {
                    objectName: "curveList"
                    shapes: root.backend.shapes
                    values: root.preview?.values ?? root.backend.curveValues
                    visibleCurves: root.visibleCurves
                    onVisibleCurvesChosen: chosen => root.visibleCurves = chosen
                }
                Layout.fillWidth: true
                Layout.fillHeight: true
            }
        }

        Timeline {
            id: timeline
            objectName: "timeline"
            view: timeView
            shapes: root.backend.shapes
            keyFrames: root.keyFrames
            featherFrames: root.featherFrames
            readyFrames: root.backend.readyFrames
            updatedFrames: root.backend.updatedFrames
            visible: !root.curvesVisible
            onFrameChosen: frame => root.choose(frame)
            Layout.fillWidth: true
        }

        Loader {
            id: curvesLoader
            active: root.curvesVisible
            visible: active
            sourceComponent: CurvePanel {
                objectName: "curvePanel"
                shapes: root.backend.shapes
                view: timeView
                visibleCurves: root.visibleCurves
                onFrameChosen: frame => root.choose(frame)
            }
            Layout.fillWidth: true
            Layout.preferredHeight: root.fitCurvesHeight(root.curvesHeight)
        }
    }
}
