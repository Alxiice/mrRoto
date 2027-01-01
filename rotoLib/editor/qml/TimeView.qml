import QtQuick

/**
 * Part of the sequence that the timeline and the curves show. It follows the current frame.
 */

QtObject {
    id: root

    required property var frames  // Those that have an image.
    required property int frame
    /// First and last frame of each group of images without an incoming mask.
    property var missingMasks: []

    readonly property int firstFrame: frames[0]
    readonly property int lastFrame: frames[frames.length - 1]
    readonly property int fullLength: Math.max(lastFrame - firstFrame, 1)

    /// First visible frame, and number of frames after it. They can be between two frames.
    property real start: firstFrame
    property real length: fullLength
    readonly property real end: start + length

    onFrameChanged: {
        if (frame < start)
            moveTo(frame)
        else if (frame > end)
            moveTo(frame - length)
    }

    /// Return true if a frame is visible.
    function contains(frame) {
        return frame >= start && frame <= end
    }

    /// Return the frame with an image that is the closest to a number.
    function closestFrame(number) {
        return frames.reduce((best, frame) =>
            Math.abs(frame - number) < Math.abs(best - number) ? frame : best)
    }

    /// Start from another frame, without leaving the sequence.
    function moveTo(frame) {
        start = roundOff(Math.max(firstFrame, Math.min(frame, firstFrame + fullLength - length)))
    }

    /// Zoom around a frame, which does not move. At least 4 frames stay visible.
    function zoomAround(factor, frame) {
        const before = length
        length = roundOff(Math.min(Math.max(length / factor, 4), fullLength))
        moveTo(frame - (frame - start) * length / before)
    }

    /// Round to a fraction that computers store exactly. Otherwise, the end could be just before
    /// the last frame, and hide it.
    function roundOff(number) {
        return Math.round(number * 1024) / 1024
    }
}
