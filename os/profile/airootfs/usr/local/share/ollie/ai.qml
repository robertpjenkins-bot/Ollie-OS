// Ollie AI (ollie-ai, ai.py): the chatbot that runs on this computer, in a
// panel down the right of the screen (Plasma's layer shell). Windows key + A
// opens and closes it; Escape closes it.
// Reads what to show from the JSON file ai.py writes (state=FILE): status
// (ready, pick: no brain in use yet, notsetup: off, noserver), the brains,
// a download (size, pct, text or error), messages, busy...
// Says on the console: OLLIE-AI ask "TEXT" | new | stop | app N | folder |
// on | get SIZE | use SIZE | remove SIZE | retry | quit (SIZE: small,
// medium or large: the brains, downloaded, switched and deleted here) |
// team SIZE | team model:NAME | team off (a second brain that checks and
// adds to each answer) | use-model NAME | remove-model NAME (other models
// Ollama has, found each time it opens) | add PATH (a .gguf model file found
// in Downloads or Ollie AI/Brains) | effort fast|balanced|smart (Speed:
// Fastest, Balanced or Smartest) | usb-copy DEV | usb-move DEV (every brain
// onto a USB drive; moving frees the space here) | usb-ok | answer "TEXT"
// (the person's answer to a question Ollie AI asked: st.question {text, choices}).
// While busy, st.doing says what it is doing (since st.doing_since, in ms).
// Pictures: pick-picture (a file picker) | attach "PATH" (dropped on the
// window) | unattach N; st.attached: their names (sent with the next question).
// free-memory: the brains in memory (st.in_memory) are taken out of it.
// Chats page: open-chat "ID" | delete-chat "ID" (st.chats: id, title, when,
// apps; st.chat_id: the chat in the window) | play "NAME" (st.games).
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import org.kde.layershell 1.0 as LayerShell

Window {
    id: win
    visible: true
    color: "transparent"
    title: "Ollie AI"
    // A panel 460 wide down the right of a wide screen. On a narrow screen (a
    // small or upright one) it takes the whole width: Plasma sizes it to the
    // screen then (a narrower panel was put partly past its right edge there).
    readonly property bool narrow: Screen.width < 760
    width: narrow ? Screen.width : 460
    height: Screen.height
    LayerShell.Window.scope: "ollie-ai"
    LayerShell.Window.layer: LayerShell.Window.LayerTop
    LayerShell.Window.anchors: narrow ? (LayerShell.Window.AnchorLeft | LayerShell.Window.AnchorRight | LayerShell.Window.AnchorTop | LayerShell.Window.AnchorBottom)
                                      : (LayerShell.Window.AnchorRight | LayerShell.Window.AnchorTop | LayerShell.Window.AnchorBottom)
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
    // "small" → "Small"; another model keeps its own name.
    function brainName(n) { return ({ small: "Small", medium: "Medium", large: "Large", genius: "Genius", games: "Game Maker" })[n] || (n || "") }

    property var st: ({ status: "noserver", messages: [], busy: false, sizes: {}, mem: 0 })
    property int shownCount: 0
    property bool showBrains: false
    property bool showChats: false   // the Chats page: saved chats and the games made
    readonly property bool onChat: !showBrains && !showChats
    function load() {
        const x = new XMLHttpRequest();
        x.onreadystatechange = function () {
            if (x.readyState !== XMLHttpRequest.DONE || !x.responseText)
                return;
            try {
                const s = JSON.parse(x.responseText);
                if (x.responseText === win.lastState)
                    return;
                win.lastState = x.responseText;
                st = s;
                win.syncMessages(s.messages || [], s.chat_id || "");
            } catch (e) {}
        };
        x.open("GET", "file://" + arg("state"));
        x.send();
    }
    // (Read often: new words show as they come.)
    Timer { interval: 60; running: true; repeat: true; triggeredOnStart: true; onTriggered: win.load() }
    property string lastState: ""

    // The chat's messages, kept in a list that is changed, not made again:
    // only the message being written changes as words come (not choppy).
    ListModel { id: chatModel }
    property string chatId: ""
    function syncMessages(msgs, cid) {
        if (cid !== chatId) {
            chatModel.clear();
            chatId = cid;
            list.follow = true;
        }
        for (let i = 0; i < msgs.length; i++) {
            const o = Object.assign({}, msgs[i]);
            const text = o.text || "";
            delete o.text;
            const j = JSON.stringify(o);
            if (i < chatModel.count) {
                const it = chatModel.get(i);
                if (JSON.parse(it.mjson).role !== o.role) {
                    chatModel.remove(i, chatModel.count - i);
                    chatModel.append({ mjson: j, mtext: text });
                    continue;
                }
                if (it.mjson !== j)
                    chatModel.setProperty(i, "mjson", j);
                if (it.mtext !== text)
                    chatModel.setProperty(i, "mtext", text);
            } else {
                chatModel.append({ mjson: j, mtext: text });
            }
        }
        if (chatModel.count > msgs.length)
            chatModel.remove(msgs.length, chatModel.count - msgs.length);
    }

    function send() {
        const t = input.text.trim();
        if (!t)
            return;
        if (st.question)          // an answer to its question
            say("answer " + JSON.stringify(t));
        else if (!st.busy)
            say("ask " + JSON.stringify(t));
        else
            return;
        input.text = "";
        list.follow = true;
    }
    // (For "… 12 s": the seconds it has been doing it.)
    property double now: Date.now()
    Timer { interval: 1000; running: win.st.busy; repeat: true; onTriggered: win.now = Date.now() }

    Shortcut { sequence: "Escape"; onActivated: win.say("quit") }

    Rectangle {
        anchors.fill: parent
        color: win.panel
        // A picture dragged onto Ollie AI: for the next question.
        DropArea {
            anchors.fill: parent
            onDropped: drop => {
                for (let i = 0; i < drop.urls.length; i++) {
                    const u = drop.urls[i].toString();
                    if (u.indexOf("file://") === 0)
                        win.say("attach " + JSON.stringify(decodeURIComponent(u.substring(7))));
                }
            }
        }
        radius: 0
        border.color: "#26346B"

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 16
            spacing: 12

            // --- Top: name, what runs it, close; then new chat, brains, folder ---
            // (Two rows, and everything can shrink: it fits however wide the
            // buttons are drawn and however narrow the screen is.)
            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                Image { source: "file:///usr/share/icons/hicolor/64x64/apps/ollie-ai.png"; sourceSize: Qt.size(36, 36); Layout.preferredWidth: 36; Layout.preferredHeight: 36 }
                ColumnLayout {
                    spacing: 0
                    Layout.fillWidth: true
                    Layout.preferredWidth: 100
                    Layout.minimumWidth: 0
                    Label { text: "Ollie AI"; color: win.ink; font.pixelSize: 22; font.bold: true; Layout.fillWidth: true; elide: Text.ElideRight }
                    Label {
                        Layout.fillWidth: true; elide: Text.ElideRight
                        text: win.st.status === "ready" ? win.brainName(win.st.size === "other" ? win.st.model : win.st.size) + (win.st.team ? " + " + win.brainName(win.st.team) + " (team)" : "") + " · runs on this computer" : "runs on this computer"
                        color: win.dim; font.pixelSize: 13
                    }
                }
                ToolButton {
                    Layout.alignment: Qt.AlignTop
                    onClicked: win.say("quit")
                    contentItem: Label { text: "\u2715"; color: win.ink; font.pixelSize: 20; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
                }
            }
            RowLayout {
                Layout.fillWidth: true
                spacing: 6
                component Top: Button {
                    Layout.fillWidth: true
                    Layout.preferredWidth: 10
                    Layout.minimumWidth: 0
                    flat: true
                    palette.buttonText: win.ink
                    contentItem: Label { text: parent.text; color: win.ink; font.pixelSize: 14; horizontalAlignment: Text.AlignHCenter; elide: Text.ElideRight }
                    background: Rectangle { radius: 8; color: parent.down ? "#2A3A75" : parent.hovered ? "#22306A" : win.bubble }
                }
                Top { text: "New chat"; visible: win.st.status === "ready" && win.onChat; onClicked: win.say("new") }
                Top { text: win.showChats ? "Back to chat" : "Chats"; visible: win.st.status === "ready"; onClicked: { win.showBrains = false; win.showChats = !win.showChats; } }
                Top { text: win.showBrains ? "Back to chat" : "Brains"; visible: win.st.status === "ready"; onClicked: { win.showChats = false; win.showBrains = !win.showBrains; } }
                Top { text: "Folder"; onClicked: win.say("folder") }
            }
            // Speed: how hard it thinks (Fastest: quick short answers, no
            // thinking first; Smartest: it thinks it over first, slower).
            RowLayout {
                visible: win.st.status === "ready" && win.onChat
                Layout.fillWidth: true
                spacing: 6
                Label { text: "Speed"; color: win.dim; font.pixelSize: 13 }
                Repeater {
                    model: [["fast", "\u26a1 Fastest"], ["balanced", "Balanced"], ["smart", "Smartest"]]
                    delegate: Button {
                        required property var modelData
                        readonly property bool on: (win.st.effort || "fast") === modelData[0]
                        Layout.fillWidth: true
                        Layout.preferredWidth: 10
                        Layout.minimumWidth: 0
                        flat: true
                        onClicked: win.say("effort " + modelData[0])
                        contentItem: Label { text: parent.modelData[1]; color: parent.on ? "#04201C" : win.ink; font.pixelSize: 13; font.bold: parent.on; horizontalAlignment: Text.AlignHCenter; elide: Text.ElideRight }
                        background: Rectangle { radius: 8; color: parent.on ? win.teal : parent.hovered ? "#22306A" : "transparent"; border.color: parent.on ? win.teal : "#26346B" }
                    }
                }
            }

            // --- Off (said No, or an older Ollie OS): turn it on ---
            ColumnLayout {
                visible: win.st.status === "notsetup"
                Layout.fillWidth: true
                spacing: 10
                Label {
                    Layout.fillWidth: true; wrapMode: Text.WordWrap; color: win.ink; font.pixelSize: 16
                    text: "Ollie AI is off. Turn it on to get Ollama, the program that runs it, then pick its brain."
                }
                Button { text: "Turn on Ollie AI"; highlighted: true; onClicked: win.say("on") }
            }
            Label {
                visible: win.st.status === "noserver"
                Layout.fillWidth: true; wrapMode: Text.WordWrap; color: win.ink; font.pixelSize: 16
                text: "Ollie AI is starting\u2026"
            }

            // --- The brains: download, use, delete (and how a download goes) ---
            ScrollView {
                id: brainsView
                visible: win.st.status === "pick" || (win.st.status === "ready" && win.showBrains)
                Layout.fillWidth: true
                Layout.fillHeight: true
                contentWidth: availableWidth
                clip: true
            ColumnLayout {
                width: brainsView.availableWidth
                spacing: 10
                Label {
                    Layout.fillWidth: true; wrapMode: Text.WordWrap; color: win.ink; font.pixelSize: 16
                    text: win.st.status === "pick"
                        ? "Pick Ollie AI's brain. It is downloaded once, then works without the internet. Bigger is smarter but needs more memory (this computer has " + win.st.mem + " GB)."
                        : "Ollie AI's brains. You can download more and switch between them (this computer has " + win.st.mem + " GB of memory). The quickest is Small; on Speed, Fastest makes any brain quicker."
                }
                Repeater {
                    model: [["small", "Small", "Quick (Phi-4-mini)"], ["medium", "Medium", "Smarter, great at explaining (Gemma 4 E4B)"], ["large", "Large", "Best at building apps and games (Qwen2.5-Coder 14B)"], ["genius", "Genius", "Thinks before it answers (on Smartest): the best at questions, maths and explaining (Qwen3 14B)"], ["games", "\ud83c\udfae Game Maker", "Built for making video games: a game kit, title screens, levels, sounds, high scores (Large's brain: nothing more to download)"]]
                    delegate: Rectangle {
                        required property var modelData
                        readonly property var b: (win.st.brains || {})[modelData[0]] || { downloaded: false, fits: false, gb: 0, mem: 0 }
                        readonly property bool inUse: win.st.size === modelData[0] && win.st.status === "ready"
                        readonly property bool getting: (win.st.download || {}).size === modelData[0] && !(win.st.download || {}).error
                        Layout.fillWidth: true
                        implicitHeight: row.implicitHeight + 20
                        radius: 12
                        color: inUse ? "#13403E" : win.bubble
                        border.color: inUse ? win.teal : "transparent"
                        ColumnLayout {
                            id: row
                            anchors.fill: parent
                            anchors.margins: 10
                            spacing: 6
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 2
                                Label { Layout.fillWidth: true; wrapMode: Text.WordWrap; text: modelData[1] + (inUse ? "  \u2713 in use" : win.st.team === modelData[0] ? "  \u2713 teammate" : b.downloaded ? "  (downloaded)" : ""); color: win.ink; font.pixelSize: 16; font.bold: true }
                                Label {
                                    Layout.fillWidth: true; wrapMode: Text.WordWrap; color: win.dim; font.pixelSize: 13
                                    text: modelData[2] + " \u00b7 about " + b.gb + " GB" + (b.fits ? "" : " \u00b7 needs " + b.mem + " GB of memory")
                                }
                            }
                            Flow {
                                Layout.fillWidth: true
                                spacing: 8
                            Button {
                                visible: !b.downloaded && !getting
                                enabled: b.fits && !(win.st.download || {}).size
                                text: "Download"
                                onClicked: win.say("get " + modelData[0])
                            }
                            Label { visible: getting; text: "Downloading\u2026"; color: win.teal }
                            Button { visible: b.downloaded && !inUse; text: "Use"; highlighted: true; onClicked: { win.say("use " + modelData[0]); win.showBrains = false; } }
                            Button {
                                visible: b.downloaded && !inUse && win.st.status === "ready"
                                text: win.st.team === modelData[0] ? "Stop teamwork" : "Teammate"
                                onClicked: win.say(win.st.team === modelData[0] ? "team off" : "team " + modelData[0])
                            }
                            Button { visible: b.downloaded && !inUse && win.st.team !== modelData[0] && modelData[0] !== "games"; text: "Delete"; onClicked: win.say("remove " + modelData[0]) }
                            }
                        }
                    }
                }
                // How a download goes, or why it stopped.
                Label {
                    visible: !!(win.st.download || {}).size || !!(win.st.download || {}).error
                    Layout.fillWidth: true; wrapMode: Text.WordWrap; font.pixelSize: 14
                    color: (win.st.download || {}).error ? "#FF8A80" : win.ink
                    text: (win.st.download || {}).error || (win.st.download || {}).text || ""
                }
                ProgressBar {
                    Layout.fillWidth: true
                    visible: !!(win.st.download || {}).size && !(win.st.download || {}).error
                    from: 0; to: 100
                    value: (win.st.download || {}).pct || 0
                }
                Button {
                    visible: !!(win.st.download || {}).error
                    text: "Try again"
                    highlighted: true
                    onClicked: win.say("retry")
                }

                // Other brains: every other model Ollama has (looked for each time).
                Label {
                    visible: (win.st.others || []).length > 0
                    text: "Other brains on this computer"; color: win.ink; font.pixelSize: 16; font.bold: true
                    Layout.topMargin: 6
                }
                Repeater {
                    model: win.st.others || []
                    delegate: Rectangle {
                        required property var modelData
                        readonly property bool inUse: win.st.size === "other" && win.st.model === modelData.model && win.st.status === "ready"
                        readonly property bool mate: win.st.team === modelData.model
                        Layout.fillWidth: true
                        implicitHeight: orow.implicitHeight + 20
                        radius: 12
                        color: inUse ? "#13403E" : win.bubble
                        border.color: inUse ? win.teal : "transparent"
                        ColumnLayout {
                            id: orow
                            anchors.fill: parent
                            anchors.margins: 10
                            spacing: 6
                            Label {
                                Layout.fillWidth: true; wrapMode: Text.WrapAnywhere; color: win.ink; font.pixelSize: 15
                                text: modelData.model + (inUse ? "  \u2713 in use" : mate ? "  \u2713 teammate" : "") + "  \u00b7 " + modelData.gb + " GB"
                            }
                            Flow {
                                Layout.fillWidth: true
                                spacing: 8
                            Button { visible: !inUse; text: "Use"; highlighted: true; onClicked: { win.say("use-model " + modelData.model); win.showBrains = false; } }
                            Button {
                                visible: !inUse && win.st.status === "ready"
                                text: mate ? "Stop teamwork" : "Teammate"
                                onClicked: win.say(mate ? "team off" : "team model:" + modelData.model)
                            }
                            Button { visible: !inUse && !mate; text: "Delete"; onClicked: win.say("remove-model " + modelData.model) }
                            }
                        }
                    }
                }

                // Model files found in Downloads or Ollie AI/Brains: add them.
                Label {
                    visible: (win.st.found || []).length > 0 || !!win.st.adding
                    text: "Found model files"; color: win.ink; font.pixelSize: 16; font.bold: true
                    Layout.topMargin: 6
                }
                Label {
                    visible: !!win.st.adding
                    Layout.fillWidth: true; wrapMode: Text.WordWrap; color: win.teal; font.pixelSize: 14
                    text: "Adding " + (win.st.adding || "") + "\u2026 (a minute or two)"
                }
                Repeater {
                    model: win.st.found || []
                    delegate: Rectangle {
                        required property var modelData
                        Layout.fillWidth: true
                        implicitHeight: frow.implicitHeight + 20
                        radius: 12
                        color: win.bubble
                        ColumnLayout {
                            id: frow
                            anchors.fill: parent
                            anchors.margins: 10
                            spacing: 6
                            Label {
                                Layout.fillWidth: true; wrapMode: Text.WrapAnywhere; color: win.ink; font.pixelSize: 15
                                text: modelData.file + "  \u00b7 " + modelData.gb + " GB" + (modelData.usb ? "  \u00b7 on the USB drive " + modelData.usb : "")
                            }
                            Button { text: "Add"; enabled: !win.st.adding; highlighted: true; onClicked: win.say("add " + modelData.path) }
                        }
                    }
                }

                // USB drive: copy or move every brain onto it (to free space, or
                // to take them to another Ollie OS computer: there, Add).
                Label {
                    text: "USB drive"; color: win.ink; font.pixelSize: 16; font.bold: true
                    Layout.topMargin: 6
                }
                Label {
                    visible: (win.st.drives || []).length === 0
                    Layout.fillWidth: true; wrapMode: Text.WordWrap; color: win.dim; font.pixelSize: 13
                    text: "Put in a USB drive to copy or move all the brains onto it: to free space here, or to take them to another Ollie OS computer."
                }
                Repeater {
                    model: win.st.drives || []
                    delegate: Rectangle {
                        id: drv
                        required property var modelData
                        property string sure: ""  // "copy" or "move": pressed once, asking
                        // A drive formatted for brains already (ext4, AI-BRAINS): not erased again.
                        readonly property bool brainsDrive: modelData.fs === "ext4" && modelData.label === "AI-BRAINS"
                        readonly property bool working: !!(win.st.usb || {}).busy
                        Layout.fillWidth: true
                        implicitHeight: urow.implicitHeight + 20
                        radius: 12
                        color: win.bubble
                        ColumnLayout {
                            id: urow
                            anchors.fill: parent
                            anchors.margins: 10
                            spacing: 6
                            Label {
                                Layout.fillWidth: true; wrapMode: Text.WordWrap; color: win.ink; font.pixelSize: 15
                                text: "\ud83d\udcbe " + drv.modelData.label + "  \u00b7 " + (drv.modelData.free_gb !== null ? drv.modelData.free_gb + " GB free of " : "") + drv.modelData.size_gb + " GB"
                            }
                            Label {
                                Layout.fillWidth: true; wrapMode: Text.WordWrap; color: win.dim; font.pixelSize: 13
                                text: drv.brainsDrive ? "Formatted for brains already: new brains are added to it."
                                    : "It is formatted for brains first (ext4: other Ollie OS computers can read it; Windows and Macs can't)."
                            }
                            Label {
                                visible: drv.sure !== ""
                                Layout.fillWidth: true; wrapMode: Text.WordWrap; color: "#FFD36B"; font.pixelSize: 14; font.bold: true
                                text: (drv.brainsDrive ? "" : "\u26a0 This ERASES everything on " + drv.modelData.label + ". ")
                                    + (drv.sure === "move" ? "Each brain is copied, checked, then deleted from this computer. " : "")
                                    + "Press it again to go on."
                            }
                            Flow {
                                Layout.fillWidth: true
                                spacing: 8
                                Button {
                                    text: drv.sure === "copy" ? (drv.brainsDrive ? "Copy (sure)" : "Erase and copy") : "Copy brains here"
                                    enabled: !drv.working
                                    onClicked: {
                                        if (drv.sure === "copy" || drv.brainsDrive) { drv.sure = ""; win.say("usb-copy " + drv.modelData.dev); }
                                        else drv.sure = "copy";
                                    }
                                }
                                Button {
                                    text: drv.sure === "move" ? (drv.brainsDrive ? "Move (sure)" : "Erase and move") : "Move brains here"
                                    enabled: !drv.working
                                    onClicked: { if (drv.sure === "move") { drv.sure = ""; win.say("usb-move " + drv.modelData.dev); } else drv.sure = "move"; }
                                }
                                Button { visible: drv.sure !== ""; text: "Cancel"; onClicked: drv.sure = "" }
                            }
                        }
                    }
                }
                Label {
                    visible: !!(win.st.usb || {}).text
                    Layout.fillWidth: true; wrapMode: Text.WordWrap; font.pixelSize: 14
                    color: (win.st.usb || {}).error ? "#FF8A80" : (win.st.usb || {}).done ? win.teal : win.ink
                    text: (win.st.usb || {}).text || ""
                }
                ProgressBar {
                    Layout.fillWidth: true
                    visible: !!(win.st.usb || {}).busy
                    from: 0; to: 100
                    indeterminate: (win.st.usb || {}).pct === null || (win.st.usb || {}).pct === undefined
                    value: (win.st.usb || {}).pct || 0
                }
                Button { visible: !!((win.st.usb || {}).done || (win.st.usb || {}).error); text: "OK"; onClicked: win.say("usb-ok") }

                // The brains in memory (RAM): they stay loaded (quick answers); freed here.
                Label {
                    visible: (win.st.in_memory || []).length > 0
                    Layout.fillWidth: true; wrapMode: Text.WordWrap; color: win.dim; font.pixelSize: 13
                    Layout.topMargin: 6
                    text: "In memory now: " + (win.st.in_memory || []).join(", ") + ". A brain is loaded once and stays there until the computer is turned off, so answers start right away."
                }
                Button {
                    visible: (win.st.in_memory || []).length > 0
                    text: "Free the memory (for a big game)"
                    enabled: !win.st.busy
                    onClicked: win.say("free-memory")
                }

                // Teamwork: what it is.
                Label {
                    visible: win.st.status === "ready"
                    Layout.fillWidth: true; wrapMode: Text.WordWrap; color: win.dim; font.pixelSize: 13
                    Layout.topMargin: 6
                    text: win.st.team
                        ? "Teamwork is on: " + win.brainName(win.st.team) + " reads each answer, fixes mistakes and adds what was missing. Answers take longer, and both brains need memory at once."
                        : "Teamwork: press Teammate on another downloaded brain and two brains answer together: the second one checks and improves each answer. Slower, and both need memory at once."
                }
                Label {
                    Layout.fillWidth: true; wrapMode: Text.WordWrap; color: win.dim; font.pixelSize: 13
                    text: "Have a model file (.gguf)? Put it in Downloads or in the Ollie AI folder's Brains folder: Ollie AI finds it at each start and each time it opens, and adds it by itself."
                }
            }
            }

            // --- Chats: the games made (to play) and the saved chats (to go on with) ---
            ScrollView {
                id: chatsView
                visible: win.st.status === "ready" && win.showChats
                Layout.fillWidth: true
                Layout.fillHeight: true
                contentWidth: availableWidth
                clip: true
                ColumnLayout {
                    width: chatsView.availableWidth
                    spacing: 10
                    Label { text: "My games"; color: win.ink; font.pixelSize: 16; font.bold: true }
                    Label {
                        visible: (win.st.games || []).length === 0
                        Layout.fillWidth: true; wrapMode: Text.WordWrap; color: win.dim; font.pixelSize: 13
                        text: "The games and apps Ollie AI makes for you are kept here (and in the Ollie AI folder's Apps, and the apps menu)."
                    }
                    Flow {
                        Layout.fillWidth: true
                        spacing: 8
                        Repeater {
                            model: win.st.games || []
                            delegate: Button {
                                required property var modelData
                                text: "\u25b6 " + modelData
                                onClicked: win.say("play " + JSON.stringify(modelData))
                            }
                        }
                    }
                    Label { text: "Saved chats"; color: win.ink; font.pixelSize: 16; font.bold: true; Layout.topMargin: 8 }
                    Label {
                        Layout.fillWidth: true; wrapMode: Text.WordWrap; color: win.dim; font.pixelSize: 13
                        text: (win.st.chats || []).length ? "Every chat is saved by itself, with its games. Open one to go on with it (like \u201cmake the game faster\u201d)."
                                                          : "Every chat is saved by itself after each answer: they will be here."
                    }
                    Repeater {
                        model: win.st.chats || []
                        delegate: Rectangle {
                            id: chatRow
                            required property var modelData
                            property bool sure: false
                            readonly property bool current: modelData.id === win.st.chat_id
                            Layout.fillWidth: true
                            implicitHeight: crow.implicitHeight + 20
                            radius: 12
                            color: current ? "#13403E" : win.bubble
                            border.color: current ? win.teal : "transparent"
                            ColumnLayout {
                                id: crow
                                anchors.fill: parent
                                anchors.margins: 10
                                spacing: 4
                                Label { Layout.fillWidth: true; elide: Text.ElideRight; text: chatRow.modelData.title; color: win.ink; font.pixelSize: 15; font.bold: true }
                                Label {
                                    Layout.fillWidth: true; wrapMode: Text.WordWrap; color: win.dim; font.pixelSize: 13
                                    text: chatRow.modelData.when + (chatRow.current ? "  \u00b7 open now" : "")
                                        + ((chatRow.modelData.apps || []).length ? "  \u00b7 games: " + chatRow.modelData.apps.join(", ") : "")
                                }
                                Flow {
                                    Layout.fillWidth: true
                                    spacing: 8
                                    Button {
                                        visible: !chatRow.current
                                        text: "Open"
                                        highlighted: true
                                        enabled: !win.st.busy
                                        onClicked: { win.say("open-chat " + JSON.stringify(chatRow.modelData.id)); win.showChats = false; }
                                    }
                                    Repeater {
                                        model: chatRow.modelData.apps || []
                                        delegate: Button {
                                            required property var modelData
                                            text: "\u25b6 " + modelData
                                            onClicked: win.say("play " + JSON.stringify(modelData))
                                        }
                                    }
                                    Button {
                                        visible: !chatRow.current
                                        text: chatRow.sure ? "Delete (sure)" : "Delete"
                                        onClicked: { if (chatRow.sure) win.say("delete-chat " + JSON.stringify(chatRow.modelData.id)); chatRow.sure = !chatRow.sure; }
                                    }
                                }
                            }
                        }
                    }
                }
            }

            // --- The chat ---
            ListView {
                id: list
                visible: win.st.status === "ready" && win.onChat
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                spacing: 10
                model: chatModel
                // It follows the answer as it is written, unless the person
                // scrolled up to read (then it stays where they are).
                property bool follow: true
                onMovementEnded: follow = atYEnd
                onContentHeightChanged: if (follow) Qt.callLater(positionViewAtEnd)
                onCountChanged: if (follow) Qt.callLater(positionViewAtEnd)
                header: Label {
                    width: list.width
                    visible: win.st.messages.length === 0
                    height: visible ? contentHeight + 10 : 0
                    wrapMode: Text.WordWrap; color: win.dim; font.pixelSize: 15
                    text: "Hi! I'm Ollie AI. I run right here on this computer, so you can chat as much as you like.\n\nAsk me anything, ask me about your files, or say “make me a game where…” and I'll build it and open it."
                }
                delegate: Column {
                    id: msg
                    required property string mjson
                    required property string mtext
                    required property int index
                    readonly property var m: JSON.parse(mjson)
                    // The words appear smoothly, a few at a time, as they come
                    // (a message that was already there shows at once).
                    property int shown: (win.st.busy && index === list.count - 1 && m.role !== "user") ? 0 : mtext.length
                    property string before: mtext
                    onMtextChanged: {
                        if (mtext.indexOf(before.substring(0, Math.min(shown, before.length))) !== 0)
                            shown = 0;
                        before = mtext;
                    }
                    readonly property string shownText: shown >= mtext.length ? mtext : mtext.substring(0, shown)
                    Timer {
                        interval: 16
                        repeat: true
                        running: msg.shown < msg.mtext.length
                        onTriggered: msg.shown = Math.min(msg.mtext.length, msg.shown + Math.max(1, Math.ceil((msg.mtext.length - msg.shown) / 12)))
                    }
                    width: list.width
                    spacing: 6
                    Label {
                        visible: m.role !== "user" && !!m.who
                        text: m.who || ""
                        color: win.dim; font.pixelSize: 12; font.bold: true
                    }
                    Repeater {
                        model: msg.m.images || []
                        delegate: Image {
                            required property var modelData
                            x: parent.width - width
                            source: "file://" + modelData
                            sourceSize.width: 400
                            width: Math.min(220, list.width * 0.6)
                            height: implicitHeight > 0 ? width * implicitHeight / implicitWidth : 0
                            fillMode: Image.PreserveAspectFit
                            asynchronous: true
                        }
                    }
                    Rectangle {
                        readonly property bool mine: m.role === "user"
                        x: mine ? parent.width - width : 0
                        width: Math.min(parent.width * 0.88, words.implicitWidth + 24)
                        height: words.implicitHeight + 18
                        radius: 14
                        color: mine ? win.teal : win.bubble
                        border.color: m.asks ? "#FFD36B" : "transparent"
                        border.width: 2
                        Text {
                            id: words
                            x: 12; y: 9
                            width: Math.min(list.width * 0.88 - 24, implicitWidth)
                            text: msg.shownText
                            textFormat: m.role === "user" ? Text.PlainText : Text.MarkdownText
                            wrapMode: Text.Wrap
                            color: parent.mine ? "#04201C" : win.ink
                            font.pixelSize: 15
                            onLinkActivated: link => Qt.openUrlExternally(link)
                        }
                    }
                    Button {
                        visible: !!m.app
                        text: "Make it an app and open it"
                        onClicked: win.say("app " + index)
                    }
                }
                ScrollBar.vertical: ScrollBar {}
            }
            Item { visible: win.st.status === "notsetup" || win.st.status === "noserver"; Layout.fillHeight: true }

            // --- What it is doing now (and for how long) ---
            RowLayout {
                visible: win.st.status === "ready" && win.onChat && win.st.busy && !!win.st.doing
                Layout.fillWidth: true
                spacing: 8
                BusyIndicator { running: parent.visible && !win.st.question; visible: !win.st.question; Layout.preferredWidth: 26; Layout.preferredHeight: 26 }
                Label {
                    Layout.fillWidth: true; wrapMode: Text.WordWrap; color: win.st.question ? "#FFD36B" : win.dim; font.pixelSize: 14
                    text: (win.st.doing || "") + (win.st.question ? ": press an answer or type one" : "\u2026") + "  \u00b7 " + Math.max(0, Math.round((win.now - (win.st.doing_since || win.now)) / 1000)) + " s"
                }
            }
            // --- Its question: an answer to press ---
            Flow {
                visible: win.st.status === "ready" && win.onChat && !!win.st.question && (win.st.question.choices || []).length > 0
                Layout.fillWidth: true
                spacing: 8
                Repeater {
                    model: win.st.question ? win.st.question.choices : []
                    delegate: Button {
                        required property var modelData
                        text: modelData
                        highlighted: true
                        onClicked: win.say("answer " + JSON.stringify(modelData))
                    }
                }
            }

            // --- Pictures for the next question ---
            Flow {
                visible: win.st.status === "ready" && win.onChat && (win.st.attached || []).length > 0
                Layout.fillWidth: true
                spacing: 6
                Repeater {
                    model: win.st.attached || []
                    delegate: Button {
                        required property var modelData
                        required property int index
                        text: "\ud83d\uddbc " + modelData + "  \u2715"
                        flat: true
                        onClicked: win.say("unattach " + index)
                        contentItem: Label { text: parent.text; color: win.ink; font.pixelSize: 13 }
                        background: Rectangle { radius: 8; color: win.bubble }
                    }
                }
            }

            // --- Typing ---
            RowLayout {
                visible: win.st.status === "ready" && win.onChat
                Layout.fillWidth: true
                spacing: 8
                ToolButton {
                    text: "\ud83d\udcce"
                    font.pixelSize: 20
                    enabled: !win.st.question
                    onClicked: win.say("pick-picture")
                    ToolTip.visible: hovered
                    ToolTip.text: "Add a picture (or drag one onto Ollie AI)"
                }
                ScrollView {
                    Layout.fillWidth: true
                    Layout.preferredWidth: 100
                    Layout.minimumWidth: 0
                    Layout.preferredHeight: Math.min(140, Math.max(46, input.implicitHeight))
                    TextArea {
                        id: input
                        placeholderText: win.st.question ? "Type your answer\u2026" : win.st.busy ? "Ollie AI is working\u2026"
                            : (win.st.attached || []).length ? "Ask about the picture\u2026" : "Ask Ollie AI\u2026"
                        wrapMode: TextEdit.Wrap
                        font.pixelSize: 16
                        focus: true
                        Keys.onReturnPressed: event => { if (event.modifiers & Qt.ShiftModifier) event.accepted = false; else win.send(); }
                        Keys.onEnterPressed: win.send()
                    }
                }
                Button {
                    readonly property bool sending: !win.st.busy || (!!win.st.question && input.text.trim() !== "")
                    text: sending ? "Send" : "Stop"
                    highlighted: sending
                    onClicked: sending ? win.send() : win.say("stop")
                }
            }
        }
    }
}
