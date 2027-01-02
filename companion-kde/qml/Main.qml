// SPDX-License-Identifier: MIT
// The window: a sidebar with the pages and the selected page beside it.  A
// narrow window (the tablet upright in a split, a phone) shows one of the
// two at a time; the sidebar then slides in from the edge.

pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.delegates as Delegates
import org.kde.kirigamiaddons.formcard as FormCard
import GalaxyCompanion

Kirigami.ApplicationWindow {
    id: root

    property string currentPage
    property bool closeAfterFingerprint: false

    function showPage(name) {
        const page = App.pages.find(candidate => candidate.name === name);
        if (page.component) {
            open(name, Qt.resolvedUrl(page.component), {title: page.title});
        } else {
            open(name, Qt.resolvedUrl("PlaceholderPage.qml"), {title: page.title, iconName: page.icon});
        }
    }

    function showAbout() {
        open("about", aboutPage, {});
    }

    function open(name, page, properties) {
        if (currentPage !== name) {
            currentPage = name;
            pageStack.clear();
            pageStack.push(page, properties);
        }
        if (sidebar.modal) {
            sidebar.close();
        }
    }

    title: "Galaxy Companion"
    width: 960
    height: 760
    minimumWidth: 360
    minimumHeight: 294

    pageStack.columnView.columnResizeMode: Kirigami.ColumnView.SingleColumn
    pageStack.globalToolBar.style: Kirigami.ApplicationHeaderStyle.ToolBar

    Component.onCompleted: showPage(App.initialPage)
    onClosing: close => {
        if (Fingerprint.running) {
            close.accepted = false;
            closeAfterFingerprint = true;
            Fingerprint.cancel();
        }
    }

    globalDrawer: Kirigami.OverlayDrawer {
        id: sidebar

        edge: Application.layoutDirection === Qt.RightToLeft ? Qt.RightEdge : Qt.LeftEdge
        modal: !root.wideScreen
        handleVisible: modal
        // Always there beside the page in a wide window.  Later, not now:
        // Kirigami moves the drawer to its new parent in its own handler of
        // this signal, and opening it in between loops its height binding.
        onModalChanged: Qt.callLater(() => drawerOpen = !modal)
        width: Kirigami.Units.gridUnit * 15
        leftPadding: 0
        rightPadding: 0
        topPadding: 0
        bottomPadding: 0

        Kirigami.Theme.colorSet: Kirigami.Theme.Window
        Kirigami.Theme.inherit: false

        contentItem: ColumnLayout {
            spacing: 0

            QQC2.ToolBar {
                Layout.fillWidth: true
                Layout.preferredHeight: root.pageStack.globalToolBar.preferredHeight

                contentItem: Kirigami.Heading {
                    level: 2
                    text: root.title
                    leftPadding: Kirigami.Units.largeSpacing
                    verticalAlignment: Text.AlignVCenter
                    elide: Text.ElideRight
                }
            }

            QQC2.ScrollView {
                Layout.fillWidth: true
                Layout.fillHeight: true

                ListView {
                    model: App.pages
                    topMargin: Kirigami.Units.smallSpacing
                    bottomMargin: Kirigami.Units.smallSpacing

                    delegate: Delegates.RoundedItemDelegate {
                        required property var modelData

                        text: modelData.title
                        icon.name: modelData.icon
                        highlighted: root.currentPage === modelData.name
                        onClicked: root.showPage(modelData.name)
                    }
                }
            }

            Kirigami.Separator {
                Layout.fillWidth: true
            }

            Delegates.RoundedItemDelegate {
                Layout.fillWidth: true
                Layout.margins: Kirigami.Units.smallSpacing

                text: App.tr("About")
                icon.name: "help-about-symbolic"
                highlighted: root.currentPage === "about"
                onClicked: root.showAbout()
            }
        }
    }

    // What a helper or a read could not do, whichever page asked.
    Connections {
        target: Battery

        function onChangeFailed(message) {
            root.showPassiveNotification(message, "long");
        }

        function onReadFailed(message) {
            root.showPassiveNotification(message, "long");
        }
    }

    Connections {
        target: Sound

        function onSaveFailed(message) {
            root.showPassiveNotification(message, "long");
        }
    }

    Connections {
        target: SpeakerProtection

        function onReadFailed(message) {
            root.showPassiveNotification(message, "long");
        }
    }

    Connections {
        target: Developer

        function onChangeFailed(message) {
            root.showPassiveNotification(message, "long");
        }

        function onReadFailed(message) {
            root.showPassiveNotification(message, "long");
        }
    }

    Connections {
        target: System

        function onChangeFailed(message) {
            root.showPassiveNotification(message, "long");
        }
    }

    Connections {
        target: Display

        function onChangeFailed(message) {
            root.showPassiveNotification(message, "long");
        }
    }

    Connections {
        target: BackgroundApps

        function onChangeFailed(message) {
            root.showPassiveNotification(message, "long");
        }
    }

    Connections {
        target: Encryption

        function onChangeFailed(message) {
            root.showPassiveNotification(message, "long");
        }
    }

    Connections {
        target: Gps

        function onChangeFailed(message) {
            root.showPassiveNotification(message, "long");
        }
    }

    Connections {
        target: Dualboot

        function onFailed(message) {
            root.showPassiveNotification(message, "long");
        }
    }

    // A fingerprint operation holds the reader: Escape cancels it, and the
    // window closes only after it has been released.
    Connections {
        target: Fingerprint

        function onChanged() {
            if (root.closeAfterFingerprint && !Fingerprint.running) {
                root.close();
            }
        }
    }

    Shortcut {
        enabled: Fingerprint.running
        sequence: "Escape"
        onActivated: Fingerprint.cancel()
    }

    Component {
        id: aboutPage

        FormCard.AboutPage {
            aboutData: App.aboutData
        }
    }
}
