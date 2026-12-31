"""What the curves panel draws."""
from itertools import pairwise
from typing import Any

from rotoLib.curves import CONSTANT, Curve


def describeCurves(curve: Curve, firstFrame: int, lastFrame: int) -> list[dict[str, Any]]:
    """Return one line to draw for each value of a curve, which must have a single row of values.

    A line has its SVG path, with the frames along x, the lowest and the highest values that it
    needs between the first and the last frame, and the frame and the value of each key. For each
    pair of neighbour keys, it also has the frame and the value where the handle of the first one
    ends, then the handle of the second one, or None after a constant key.
    """
    frames = sorted(curve.keys)
    # Between two keys, the curve is exactly a bezier, so its control points are enough.
    parts = [curve.getControlPoints(first, second) for first, second in pairwise(frames)]
    ends = [curve.getValueAt(firstFrame), curve.getValueAt(lastFrame)]

    def describeLine(column: int) -> dict[str, Any]:
        keys = [[frame, float(curve.keys[frame].values[column])] for frame in frames]
        # The value holds before the first key and after the last one.
        path = [f"M{min(firstFrame, frames[0])} {keys[0][1]:.3f}H{frames[0]}"]
        values = [float(end[column]) for end in ends]
        values += [value for frame, value in keys if firstFrame <= frame <= lastFrame]
        handles: list[list[list[float]] | None] = []
        for times, points in parts:
            heights = [float(point[column]) for point in points]
            if curve.keys[int(times[0])].interpolation == CONSTANT:
                path.append(f"H{times[3]}V{heights[3]:.3f}")
                handles.append(None)
            else:
                path.append("C" + " ".join(f"{time:.3f} {height:.3f}"
                                           for time, height in zip(times[1:], heights[1:])))
                if times[0] < lastFrame and times[3] > firstFrame:
                    values += heights
                handles.append([[times[1], heights[1]], [times[2], heights[2]]])
        path.append(f"H{max(lastFrame, frames[-1])}")
        return {"path": "".join(path), "lowest": min(values), "highest": max(values),
                "keys": keys, "handles": handles}

    return [describeLine(column) for column in range(len(curve.keys[frames[0]].values))]
