// SPDX-License-Identifier: MIT
// A row that names a reading and shows its value at the far end.

import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard

FormCard.FormTextDelegate {
    id: delegate

    property string value

    trailing: QQC2.Label {
        text: delegate.value
        color: Kirigami.Theme.disabledTextColor
        horizontalAlignment: Text.AlignRight
        // One line while it fits; a long value wraps instead of pushing the
        // title out of the row.
        wrapMode: Text.Wrap
        Layout.maximumWidth: delegate.width * 0.6
    }
}
