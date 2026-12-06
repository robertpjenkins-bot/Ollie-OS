// Ollie AI (ollie-ai, ai.py): the chatbot that runs on this computer, in a
// panel down the right of the screen (Plasma's layer shell). Windows key + A
// opens and closes it; Escape closes it.
// Reads what to show from the JSON file ai.py writes (state=FILE): status
// (ready, notsetup, downloading, error, noserver, nomodel), messages, busy...
// Says on the console: OLLIE-AI ask "TEXT" | new | stop | app N | folder |
// setup small|medium|large | quit.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import org.kde.layershell 1.0 as LayerShell

Window {
    id: win
    visible: true
    color: "transparent"
    title: "Ollie AI"
    width: Math.min(480, Screen.width)
    height: Screen.height
    LayerShell.Window.scope: "ollie-ai"
    LayerShell.Window.layer: LayerShell.Window.LayerTop
    LayerShell.Window.anchors: LayerShell.Window.AnchorRight | LayerShell.Window.AnchorTop | LayerShell.Window.AnchorBottom
    LayerShell.Window.keyboardInteractivity: LayerShell.Window.KeyboardInteractivityOnDemand
    LayerShell.Window.exclusionZone: 0

    readonly property color ink: "#EEF3FF"
    readonly property color dim: "#A9B6DC"
    readonly property color teal: "#14B8A6"
    readonly property color panel: "#0E1736"
    readonly property color bubble: "#1A2756"

    function arg(n) {
        const a = Qt.application.arguments;
        for (let i = 0; i < a.length; i++)
            if (a[i].indexOf(n + "=") === 0)
                return a[i].substring(n.length + 1);
        return "";
    }
    function say(w) { console.log("OLLIE-AI " + w) }

    property var st: ({ status: "noserver", messages: [], busy: false, sizes: {}, mem: 0 })
    property int shownCount: 0
    function load() {
        const x = new XMLHttpRequest();
        x.onreadystatechange = function () {
            if (x.readyState !== XMLHttpRequest.DONE || !x.responseText)
                return;
            try {
                const s = JSON.parse(x.responseText);
                const grew = s.messages.length !== st.messages.length || (s.messages.length && st.messages.length && s.messages[s.messages.length - 1].text !== st.messages[st.messages.length - 1].text);
                st = s;
                if (grew)
                    Qt.callLater(() => list.positionViewAtEnd());
            } catch (e) {}
        };
        x.open("GET", "file://" + arg("state"));
        x.send();
    }
    Timer { interval: 150; running: true; repeat: true; triggeredOnStart: true; onTriggered: win.load() }

    function send() {
        const t = input.text.trim();
        if (!t || st.busy)
            return;
        say("ask " + JSON.stringify(t));
        input.text = "";
    }

    Shortcut { sequence: "Escape"; onActivated: win.say("quit") }

    Rectangle {
        anchors.fill: parent
        color: win.panel
        radius: 0
        border.color: "#26346B"

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 16
            spacing: 12

            // --- Top: name, what runs it, new chat, folder, close ---
            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                Image { source: "file:///usr/share/icons/hicolor/64x64/apps/ollie-ai.png"; sourceSize: Qt.size(36, 36); Layout.preferredWidth: 36; Layout.preferredHeight: 36 }
                ColumnLayout {
                    spacing: 0
                    Layout.fillWidth: true
                    Label { text: "Ollie AI"; color: win.ink; font.pixelSize: 22; font.bold: true }
                    Label {
                        text: win.st.status === "ready" ? (win.st.size ? win.st.size.charAt(0).toUpperCase() + win.st.size.slice(1) + " · " : "") + "runs on this computer" : "runs on this computer"
                        color: win.dim; font.pixelSize: 13
                    }
                }
                ToolButton { text: "New chat"; visible: win.st.status === "ready"; onClicked: win.say("new") }
                ToolButton { text: "Folder"; onClicked: win.say("folder") }
                ToolButton { text: "✕"; font.pixelSize: 18; onClicked: win.say("quit") }
            }

            // --- Not set up, or its model is missing: pick a size ---
            ColumnLayout {
                visible: win.st.status === "notsetup" || win.st.status === "nomodel"
                Layout.fillWidth: true
                spacing: 10
                Label {
                    Layout.fillWidth: true; wrapMode: Text.WordWrap; color: win.ink; font.pixelSize: 16
                    text: "Pick how big Ollie AI's brain should be. It is downloaded once, then works without the internet. Bigger is smarter but needs more memory. This computer has " + win.st.mem + " GB."
                }
                Repeater {
                    model: [["small", "Small", "Quick, works on most computers"], ["medium", "Medium", "Smarter"], ["large", "Large", "The smartest"]]
                    delegate: Button {
                        required property var modelData
                        readonly property var info: win.st.sizes[modelData[0]] || { mem: 0, gb: 0 }
                        readonly property bool fits: win.st.mem >= info.mem
                        Layout.fillWidth: true
                        enabled: fits
                        highlighted: modelData[0] === (win.st.mem >= 16 ? "large" : win.st.mem >= 12 ? "medium" : "small")
                        text: modelData[1] + ": " + modelData[2] + " (about " + info.gb + " GB download" + (fits ? ")" : ", needs " + info.mem + " GB of memory)")
                        onClicked: win.say("setup " + modelData[0])
                    }
                }
            }

            // --- Getting ready ---
            ColumnLayout {
                visible: win.st.status === "downloading" || win.st.status === "noserver" || win.st.status === "error"
                Layout.fillWidth: true
                spacing: 10
                Label {
                    Layout.fillWidth: true; wrapMode: Text.WordWrap; font.pixelSize: 16
                    color: win.st.status === "error" ? "#FF8A80" : win.ink
                    text: win.st.status === "downloading" ? "Getting Ollie AI ready…\n" + win.st.note.replace(/^\d+ /, "")
                        : win.st.status === "error" ? win.st.note
                        : "Ollie AI is starting…"
                }
                Button {
                    visible: win.st.status === "error"
                    text: "Try again"
                    highlighted: true
                    onClicked: win.say("retry")
                }
                ProgressBar {
                    Layout.fillWidth: true
                    visible: win.st.status === "downloading"
                    from: 0; to: 100
                    value: parseInt(win.st.note) || 0
                }
            }

            // --- The chat ---
            ListView {
                id: list
                visible: win.st.status === "ready"
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                spacing: 10
                model: win.st.messages
                header: Label {
                    width: list.width
                    visible: win.st.messages.length === 0
                    height: visible ? implicitHeight + 10 : 0
                    wrapMode: Text.WordWrap; color: win.dim; font.pixelSize: 15
                    text: "Hi! I'm Ollie AI. I run right here on this computer, so you can chat as much as you like.\n\nAsk me anything, ask me about your files, or say “make me a game where…” and I'll build it and open it."
                }
                delegate: Column {
                    required property var modelData
                    required property int index
                    width: list.width
                    spacing: 6
                    Rectangle {
                        readonly property bool mine: modelData.role === "user"
                        x: mine ? parent.width - width : 0
                        width: Math.min(parent.width * 0.88, words.implicitWidth + 24)
                        height: words.implicitHeight + 18
                        radius: 14
                        color: mine ? win.teal : win.bubble
                        Text {
                            id: words
                            x: 12; y: 9
                            width: Math.min(list.width * 0.88 - 24, implicitWidth)
                            text: modelData.text
                            textFormat: modelData.role === "user" ? Text.PlainText : Text.MarkdownText
                            wrapMode: Text.Wrap
                            color: parent.mine ? "#04201C" : win.ink
                            font.pixelSize: 15
                            onLinkActivated: link => Qt.openUrlExternally(link)
                        }
                    }
                    Button {
                        visible: !!modelData.app
                        text: "Make it an app and open it"
                        onClicked: win.say("app " + index)
                    }
                }
                ScrollBar.vertical: ScrollBar {}
            }
            Item { visible: win.st.status !== "ready"; Layout.fillHeight: true }

            // --- Typing ---
            RowLayout {
                visible: win.st.status === "ready"
                Layout.fillWidth: true
                spacing: 8
                ScrollView {
                    Layout.fillWidth: true
                    Layout.preferredHeight: Math.min(140, Math.max(46, input.implicitHeight))
                    TextArea {
                        id: input
                        placeholderText: win.st.busy ? "Ollie AI is thinking…" : "Ask Ollie AI…"
                        wrapMode: TextEdit.Wrap
                        font.pixelSize: 16
                        focus: true
                        Keys.onReturnPressed: event => { if (event.modifiers & Qt.ShiftModifier) event.accepted = false; else win.send(); }
                        Keys.onEnterPressed: win.send()
                    }
                }
                Button {
                    text: win.st.busy ? "Stop" : "Send"
                    highlighted: !win.st.busy
                    onClicked: win.st.busy ? win.say("stop") : win.send()
                }
            }
        }
    }
}
