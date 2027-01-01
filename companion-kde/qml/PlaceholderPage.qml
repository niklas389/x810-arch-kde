// SPDX-License-Identifier: MIT
// A page of the GTK window that the Plasma window does not have: its
// hardware or system is not part of the Arch image for the Galaxy Tab S9+.

import QtQuick
import org.kde.kirigami as Kirigami

Kirigami.Page {
    id: page

    required property string iconName

    Kirigami.PlaceholderMessage {
        anchors.centerIn: parent
        width: parent.width - Kirigami.Units.gridUnit * 4
        icon.name: page.iconName
        text: "Not available on this tablet"
        explanation: "This feature isn't supported by this tablet or its software."
    }
}
