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
        text: "Not part of the Plasma window"
        explanation: "This page of Galaxy Companion is for hardware or a system that the Arch "
            + "image for the Galaxy Tab S9+ does not have. Its settings are in the GTK window "
            + "(galaxy-companion)."
    }
}
