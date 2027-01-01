// SPDX-License-Identifier: MIT
// Says that Galaxy Companion's session service is not running, on the pages
// whose hardware it owns.

import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import GalaxyCompanion

Kirigami.InlineMessage {
    // What the page cannot do without it.
    required property string consequence

    Layout.fillWidth: true
    Layout.margins: Kirigami.Units.largeSpacing
    visible: Hardware.missing
    type: Kirigami.MessageType.Warning
    text: "Some features aren't available right now. " + consequence + " Try restarting the tablet."
}
