import QtQuick
import QtQuick.Controls

/**
 * Thin bar at the bottom of the window, with the size of the copies saved on the disk.
 */

Bar {
    id: root

    required property var backend

    topPadding: 2
    bottomPadding: 4

    Label {
        objectName: "diskCache"
        text: root.backend.diskCache
        font.pixelSize: 11
    }
}
