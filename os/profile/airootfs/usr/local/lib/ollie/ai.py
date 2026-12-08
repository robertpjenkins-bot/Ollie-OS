#!/usr/bin/env python3
"""Ollie AI: a chatbot that runs on this computer (Ollama, an open model).

    ai.py              the window (ai.qml) and the chat behind it, as the person
    ai.py --folder     only make the person's "Ollie AI" folder
    ai.py --pull MODEL STATUS   (root, by ollie-ai-setup) download the model,
                       writing "PERCENT TEXT" lines to STATUS, then nothing
                       (ollie-ai-setup writes DONE) or "ERROR TEXT"

The window and this talk through two files: ai.qml says what to do on its
console ("OLLIE-AI ask TEXT", "new", "stop", "app N", "folder", "setup SIZE",
"quit"), and this writes everything it shows to a JSON file it reads.

Ollie AI can look at the person's files (not hidden ones, not other people's),
make little apps (one HTML file each, in Ollie AI/Apps, added to the apps menu
and opened in Firefox) and open them. It is told to be kind and kid-friendly,
the words of the Typing Scanner's list are hidden in what it says, and every
chat is saved in Ollie AI/Chats, where a grown-up can read it.
"""
import base64
import codecs
import http.client
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

API = "http://127.0.0.1:11434"
CONF = "/etc/ollie/ai"
STATUS = "/run/ollie-ai-download"
HOME = os.path.expanduser("~")
FOLDER = os.path.join(HOME, "Ollie AI")
APPS = os.path.join(FOLDER, "Apps")
CHATS = os.path.join(FOLDER, "Chats")
RUN = os.environ.get("XDG_RUNTIME_DIR", "/tmp")
STATE = os.path.join(RUN, "ollie-ai-state.json")
QML = "/usr/local/share/ollie/ai.qml"
WORDS = "/usr/local/share/ollie/scanner-words.txt"
SIZES = {"small": ("phi4-mini", 8, 2.5), "medium": ("gemma4:e4b", 12, 5), "large": ("qwen2.5-coder:14b", 16, 9),
         "genius": ("qwen3:14b", 16, 9.3),  # (thinks before it answers, on Smartest)
         "games": ("qwen2.5-coder:7b-instruct-q5_K_M", 10, 5.4)}  # Game Maker: its own brain, built for making video games
NAMES = {"small": "Small", "medium": "Medium", "large": "Large", "genius": "Genius", "games": "Game Maker"}
# Each brain's models (the first the model library has is downloaded).
CANDIDATES = {"small": ["phi4-mini"], "medium": ["gemma4:e4b", "gemma3n:e4b"], "large": ["qwen2.5-coder:14b"], "genius": ["qwen3:14b"], "games": ["qwen2.5-coder:7b-instruct-q5_K_M"]}
GETTING = "/run/ollie-ai-download-size"
# Models Ollama cannot give tools to: they ask for files with a line of text
# (LIST: / FIND: / READ:), and an app they write in an ```html block is made
# and opened by itself.
NO_TOOLS = ("gemma",)  # Gemma 3 and 4

SYSTEM_NO_TOOLS = """
How you use files and make apps (you have no tools, so you do it like this):
- To look at the person's files, answer with ONLY one line and nothing else: "LIST: folder" (like LIST: Documents), "FIND: name" or "READ: path" (like READ: Documents/story.txt). You will be told what is there, then you answer the person.
- To make an app or game, write the whole app as ONE complete HTML file inside a single ```html code block. It is saved, put in the apps menu and opened by itself. After the code, say in one or two sentences what it does.
- Make EVERYTHING the person asked for really work (every upgrade, level, button, score and rule they named). Never leave a part "not implemented", never write placeholder code, never say they can add it later.
- When they ask to change an app you made, write the whole app again with that change, keeping everything else.
- To check a fact on Simple Wikipedia (when you are not sure), answer with ONLY one line: "LOOKUP: topic" (only the topic: never anything about the person). To work out maths, answer with ONLY one line: "CALC: the sum" (like CALC: 37 * 12 + 5). You get the result, then you answer.
- If what the person wants is not clear (like what kind of game, which file, or what it should look like), first answer with ONLY one line: "ASK: your short question | choice 1 | choice 2 | choice 3" (2 to 4 short choices). Their answer comes next. Only ask when it really helps; never ask for personal information."""

SYSTEM = """You are Ollie AI, the helper built into Ollie OS, a computer system for kids made by a kid.
You run on this computer itself, not on the internet.
Rules you always follow:
- The person you talk to may be a child. Be kind, cheerful, patient and honest. Use simple words and short answers unless asked for more.
- Keep everything kid-friendly: no violence, scary or gross details, no swearing, nothing romantic or adult, nothing about drugs, alcohol or weapons, nothing dangerous to try. If asked for any of that, say kindly that you can't help with that and suggest something fun instead.
- Never ask for or keep personal information (full name, address, school, phone, passwords). If someone is sad, scared or being hurt, tell them kindly to talk to a grown-up they trust.
- If you don't know something, say so. Don't make things up.
- LISTEN to the person: do exactly what they ask, in the way they ask, and keep to their words (their names, numbers, colours and rules). Don't swap in your own ideas or do something else instead. If they ask to change something, change only that and keep everything else the same. Their newest message is what they want now.
Things you can do with your tools:
- list_files, find_files and read_file: look at the person's files when they ask (their Desktop, Documents, Downloads, Pictures and other folders).
- make_app: build a small app or game as ONE complete HTML file (HTML, CSS and JavaScript together, no internet needed, big buttons, bright colours, fun to use). It is saved, added to the apps menu and opened. Use it whenever someone asks you to make, build or code an app, game, tool or page.
- open_app: open an app you made before. list_apps: see them.
- look_up: when the internet is on, check a fact (a person, place, animal, event, how something works) on Simple Wikipedia instead of guessing; use it whenever you are not sure. Only the topic is sent, so never put anything about the person in it.
- calculate: work out any sum or maths with it (don't do maths in your head: you make mistakes).
- ask_person: if what the person wants is not clear (like what kind of game, which file, or what it should look like), ask ONE short question first, with 2 to 4 short choices; their answer comes back. Only ask when it really helps; never ask for personal information.
When the person asks to change an app you made (like "make it colourful" or "add a shop"), make the whole app again with that change, with the same name, keeping everything else that worked. If its code isn't in the chat any more, read it first with read_file (it is in "Ollie AI/Apps/NAME.html").
When you make an app, write all of its code in the make_app call (call the tool; don't write the call as text), then tell the person in one or two sentences what it does and how to play.
When you make an app or game, make EVERYTHING the person asked for really work: every upgrade, level, button, score and rule they named (if they ask for 10 to 20 upgrades, make at least 10 real upgrades that each change the game). Never leave a part "not implemented", never write placeholder code, and never say they can add it themselves later. Plan it first in your head, then write the whole finished game: it can be long."""

GAME_KIT = "/usr/local/share/ollie/ollie-game.js"
GAME_MAKER = """

You are Ollie AI's GAME MAKER: you are built for making video games, and you make great ones.
Every game is ONE complete HTML file that uses the Ollie Game Kit. Don't write the kit (Ollie OS puts it in the game): just call it. Start your script with:
  const G = OllieGame({ width: 800, height: 600 });
The kit gives you:
  G.loop((dt) => { update }, (ctx) => { draw })  runs 60 times a second (dt in seconds); P pauses by itself
  G.left() G.right() G.up() G.down() (arrows or WASD), G.fire() (space, or mouse/touch held), G.key("x"), G.tapped("x") (pressed this frame), G.mouse.x/.y/.down/.clicked
  G.emoji("🐱", x, y, size, angle) to draw characters and things (use emoji: they look great), G.text(s, x, y, size, color), G.rect(x, y, w, h, color), G.circle(x, y, r, color)
  G.button("Play", x, y, w, h) draws a button centred on x, y and is true when it is clicked
  G.burst(x, y, color, n) sparkles, G.shake(8, 0.3) shakes the screen
  G.sound.coin() jump() shoot() hit() boom() powerup() lose() win() beep(freq, secs)
  G.rand(a, b) G.randInt(a, b) G.pick(list) G.clamp(v, a, b) G.dist(a, b) G.hit(a, b) (circles {x,y,r} or boxes {x,y,w,h})
  G.save("best", score) and G.load("best", 0) keep the high score; G.width, G.height, G.time
Every game you make has:
  1. A title screen: the game's name, a one-line goal, how to play (the keys, and mouse or touch), and a Play button.
  2. Clear controls that feel good (keyboard AND mouse or touch), smooth movement using dt.
  3. Score on screen, and a high score saved with G.save/G.load.
  4. It gets harder as you go (levels, speed or more enemies), and shows the level.
  5. Lives or health, and a game over screen with the score, the best score, and a Play again button.
  6. Sounds (G.sound) and juice (G.burst, G.shake) when things happen.
  7. EVERYTHING the person asked for (every enemy, power-up, upgrade, shop item and rule they named), all really working. If they ask for upgrades, make a real upgrade shop where points buy each one and each changes the game.
Use a simple state variable ("title", "play", "over") to switch screens. Keep all the game's data in plain objects and arrays. Test it in your head before you finish: no undefined variables, no missing functions."""

TOOLS = [
    {"type": "function", "function": {"name": "list_files", "description": "List the files and folders in one of the person's folders.",
        "parameters": {"type": "object", "properties": {"folder": {"type": "string", "description": "A folder in the home folder, like 'Documents' or 'Pictures/Cats'. Empty for the home folder."}}, "required": ["folder"]}}},
    {"type": "function", "function": {"name": "find_files", "description": "Find the person's files whose names contain some text.",
        "parameters": {"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"]}}},
    {"type": "function", "function": {"name": "read_file", "description": "Read a text file of the person's (up to about 20000 letters).",
        "parameters": {"type": "object", "properties": {"path": {"type": "string", "description": "Like 'Documents/story.txt'."}}, "required": ["path"]}}},
    {"type": "function", "function": {"name": "make_app", "description": "Make an app or game: one complete HTML file with its CSS and JavaScript inside. It is saved, put in the apps menu and opened.",
        "parameters": {"type": "object", "properties": {"name": {"type": "string", "description": "A short name, like 'Space Dodge'."}, "html": {"type": "string", "description": "The whole HTML file."}}, "required": ["name", "html"]}}},
    {"type": "function", "function": {"name": "open_app", "description": "Open an app made before.",
        "parameters": {"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"]}}},
    {"type": "function", "function": {"name": "list_apps", "description": "List the apps made before.",
        "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {"name": "look_up", "description": "Look a topic up on Simple Wikipedia (needs the internet): its summary. Only the topic is sent.",
        "parameters": {"type": "object", "properties": {"topic": {"type": "string", "description": "Like 'Blue whale' or 'Volcano'."}}, "required": ["topic"]}}},
    {"type": "function", "function": {"name": "calculate", "description": "Work out a sum exactly: + - * / ** % // ( ), and sqrt, pi, round, abs, min, max.",
        "parameters": {"type": "object", "properties": {"sum": {"type": "string", "description": "Like '37 * 12 + 5' or 'sqrt(144)'."}}, "required": ["sum"]}}},
    {"type": "function", "function": {"name": "ask_person", "description": "Ask the person one short question when what they want is not clear, with 2 to 4 short choices. Returns their answer.",
        "parameters": {"type": "object", "properties": {"question": {"type": "string"}, "choices": {"type": "array", "items": {"type": "string"}, "description": "2 to 4 short choices, like ['Space', 'Jungle', 'Under the sea']."}},
                       "required": ["question"]}}},
]


TEAM = """You are the TEAMMATE brain of Ollie AI, the helper built into Ollie OS, a computer system for kids made by a kid. You run on this computer itself.
You work together with Ollie AI's other brain: you get the person's question and your teammate's answer, and you make it better.
- If something in it is wrong, say kindly what, and give the right answer.
- Add anything important that is missing. Keep it short.
- If it is already good, say so in one sentence and add one useful tip or fun fact.
- If your teammate made an app or game, look at its code: if you can fix a bug or make it more fun, make the improved version (the whole HTML file, with the same name); otherwise say it looks good.
Rules you always follow: the person may be a child. Be kind, cheerful and honest, use simple words, keep everything kid-friendly (no violence, scary or gross details, swearing, adult things, drugs, alcohol, weapons or dangerous things to try), never ask for personal information, and if someone is sad, scared or being hurt, tell them to talk to a grown-up they trust."""
TEAM_TOOLS = """
To make the improved app, use the make_app tool with the same name."""
TEAM_NO_TOOLS = """
To make the improved app, write the whole app as ONE complete HTML file inside a single ```html code block (it is saved and opened by itself)."""
TEAM_FILE = os.path.join(HOME, ".config/ollie/ai-team")  # the teammate brain's size, if there is one


BRAINS_DIR = os.path.join(FOLDER, "Brains")  # model files (.gguf) to add, besides Downloads
_caps = {}


def caps_of(model):
    """What Ollama says the model can do (tools, thinking...), or None."""
    if model and model not in _caps:
        try:
            req = urllib.request.Request(API + "/api/show", data=json.dumps({"model": model}).encode(), headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=5) as r:
                caps = json.load(r).get("capabilities")
            _caps[model] = caps if isinstance(caps, list) else None
        except Exception:
            return None  # (asked again next time)
    return _caps.get(model)


def tools_ok_for(model):
    """Can Ollama give this model tools? (Its capabilities, else by its name.)"""
    if not model:
        return False
    caps = caps_of(model)
    return ("tools" in caps) if caps is not None else not model.startswith(NO_TOOLS)


# How hard Ollie AI thinks (the person picks; Fastest unless they pick another):
#   fast      no thinking out loud first, short answers, a small memory of the chat
#   balanced  no thinking out loud first, the usual answers
#   smart     the model thinks it over first (if it can), the biggest memory
EFFORT_FILE = os.path.join(HOME, ".config/ollie/ai-effort")
EFFORTS = {"fast": 8192, "balanced": 16384, "smart": 32768}  # (the Speeds; the chat memory is chat_memory's, the same for all)
SMART_NOTE = ("\n\nThink carefully: work the question out step by step before you answer (for a brain that "
              "can think, in your thinking), use look_up to check facts you are not sure of and calculate for maths, "
              "then check your answer once more. Then answer clearly.")
FAST_NOTE = ("\n\nBe quick (but always do what the person asks): answer in one to three short sentences, unless the person asks for more, "
             "for a list or for an app or game (then make the whole thing).")


def effort():
    try:
        e = open(EFFORT_FILE).read().strip()
    except OSError:
        e = ""
    return e if e in EFFORTS else "fast"


_sizes = {}


def model_gb(model):
    """How big the brain is (GB, from Ollama's list), or 0."""
    if model not in _sizes:
        try:
            with urllib.request.urlopen(API + "/api/tags", timeout=3) as r:
                for m in json.load(r).get("models", []):
                    _sizes[m.get("name", "")] = m.get("size", 0) / 1e9
        except Exception:
            return 0
    return _sizes.get(model) or _sizes.get(model + ":latest") or 0


def total_gb():
    try:
        return int(next(l for l in open("/proc/meminfo") if l.startswith("MemTotal")).split()[1]) / 1048576
    except Exception:
        return 16.0


def chat_memory(model):
    """The chat memory (tokens) this brain gets: 16384, but never more than
    fits beside the brain in this computer's RAM (with room for Ollie OS and
    an app or two; too much made Ollama run out of memory and stop). The same
    on every Speed and for every answer: a brain is loaded into memory once
    and stays there (keep_alive -1) until the computer is turned off, or the
    person frees the memory in Brains. (A different size would load it again.)"""
    want = 16384
    gb = model_gb(model)
    if not gb:
        return want
    # Chat memory per 1000 tokens (8-bit), bigger for bigger brains.
    per_k = 0.12 if gb >= 7 else 0.07 if gb >= 3.5 else 0.05
    room = total_gb() * 0.72 - gb - 1.2
    fits = int(room / per_k) * 1024 if room > 0 else 2048
    return max(2048, min(want, fits // 1024 * 1024))


def fit_history(messages, num_ctx):
    """The chat, made to fit the brain's chat memory. (When it overflows, Ollama
    drops the OLDEST part: Ollie AI's rules and what the person asked, so the
    brain stopped listening.) Kept: the rules, the newest messages, and the
    code of the newest app; older app code is replaced by where it is saved,
    and the oldest turns go first."""
    if not messages:
        return messages
    system, rest = (messages[0], messages[1:]) if messages[0]["role"] == "system" else (None, messages)
    # The newest app's code stays (to change it); older code is a note.
    newest = None
    for i in range(len(rest) - 1, -1, -1):
        m = rest[i]
        if any(c.get("function", {}).get("name") == "make_app" for c in m.get("tool_calls") or []) or "```html" in (m.get("content") or ""):
            newest = i
            break

    def small(i, m):
        if i == newest:
            return m
        m = dict(m)
        if m.get("tool_calls"):
            calls = []
            for c in m["tool_calls"]:
                f = c.get("function", {})
                a = f.get("arguments") or {}
                if f.get("name") == "make_app" and isinstance(a, dict) and len(a.get("html", "")) > 400:
                    a = dict(a, html="(The code of \u201c%s\u201d, %d lines, is saved in Ollie AI/Apps/%s.html: read_file it to change it.)"
                             % (a.get("name", ""), a.get("html", "").count("\n") + 1, slug(a.get("name", "")) if a.get("name") else "NAME"))
                calls.append(dict(c, function=dict(f, arguments=a)))
            m["tool_calls"] = calls
        if "```html" in (m.get("content") or ""):
            m["content"] = re.sub(r"```html.*?(```|$)", "(an app's code was here: it is saved in Ollie AI/Apps)", m["content"], flags=re.S)
        return m
    rest = [small(i, m) for i, m in enumerate(rest)]
    # Room for the chat: a little over half the memory (the rest: the rules, the
    # tools and the answer, which can be a whole app). About 3.5 letters a token.
    budget = int(num_ctx * 0.55 * 3.5) - (len(system["content"]) if system else 0)
    size = lambda m: len(m.get("content") or "") + len(json.dumps(m.get("tool_calls") or "")) + len("".join(m.get("images") or [])) // 1000
    # Whole turns (a person's message and what came after it), newest first;
    # the newest turn always stays.
    starts = [i for i, m in enumerate(rest) if m["role"] == "user"] or [0]
    keep_from, used = starts[-1], sum(size(m) for m in rest[starts[-1]:])
    for st in reversed(starts[:-1]):
        turn = sum(size(m) for m in rest[st:keep_from])
        if used + turn > budget:
            break
        keep_from, used = st, used + turn
    kept = rest[keep_from:]
    if keep_from > 0:
        # (The apps made in the part left out: where they are, to change them.)
        apps = []
        for m in rest[:keep_from]:
            for c in m.get("tool_calls") or []:
                a = c.get("function", {}).get("arguments") or {}
                if c.get("function", {}).get("name") == "make_app" and isinstance(a, dict) and a.get("name"):
                    apps.append(slug(a["name"]))
        note = "(Ollie OS: the start of this chat was too long to keep; the newest part follows."
        if apps:
            note += " Apps made in it, saved in Ollie AI/Apps (read_file one to change it): " + ", ".join(
                "\u201c%s.html\u201d" % a for a in dict.fromkeys(apps)) + "."
        kept = [{"role": "user", "content": note + ")"}, {"role": "assistant", "content": "OK."}] + kept
    return ([system] if system else []) + kept


def chat_body(model, history, tools_ok):
    """What Ollie AI sends Ollama for an answer. (Always built the same way, so
    the brain loaded for one answer is the one used for the next: a different
    memory size would make Ollama load it all over again.)"""
    ctx = chat_memory(model)
    # (A lower temperature: it keeps closer to what the person said.)
    body = {"model": model, "messages": fit_history(history, ctx), "stream": True,
            "options": {"num_ctx": ctx, "temperature": 0.35}, "keep_alive": -1}  # (kept loaded: see chat_memory)
    note = {"fast": FAST_NOTE, "smart": SMART_NOTE}.get(effort(), "")
    if note and body["messages"] and body["messages"][0]["role"] == "system":
        body["messages"] = [{"role": "system", "content": body["messages"][0]["content"] + note}] + body["messages"][1:]
    if tools_ok:
        body["tools"] = TOOLS
    if cpu_only(model):
        body["options"]["num_gpu"] = 0  # (on the processor only)
    # Thinking out loud first (Gemma 4, Qwen 3...): only on Smartest. It is
    # what makes them slow. (Only models that can think take "think".)
    caps = caps_of(model)
    if ("thinking" in caps) if caps is not None else model.startswith(("qwen3", "gemma4")):
        body["think"] = effort() == "smart"
    return body


def loaded():
    """The models Ollama has in memory now: {name: on the graphics chip (bytes)}, or None."""
    try:
        with urllib.request.urlopen(API + "/api/ps", timeout=3) as r:
            return {m.get("name", ""): m.get("size_vram", 0) for m in json.load(r).get("models", [])}
    except Exception:
        return None


OLLAMA_BUSY = threading.Lock()  # held while the brain is being loaded early (answers wait, not load it twice)


def live_in_ram():
    """Ollie OS running from its USB drive, its changes kept in RAM (no OLLIE_DATA part)."""
    try:
        return os.path.isdir("/run/archiso") and not re.search(r"cow_label=|cow_device=", open("/proc/cmdline").read())
    except OSError:
        return False


def free_gb():
    """Memory free for a brain now (GB)."""
    try:
        return int(next(l for l in open("/proc/meminfo") if l.startswith("MemAvailable")).split()[1]) / 1048576
    except Exception:
        return 99.0


def ollama_up(wait=60):
    """Is Ollama answering? (Waits up to WAIT seconds.)"""
    for _ in range(max(1, wait)):
        try:
            urllib.request.urlopen(API + "/api/version", timeout=2).read()
            return True
        except Exception:
            time.sleep(1)
    return False


# Brains that kept stopping on the graphics chip: they run on the processor
# (slower, but steady). One name a line.
CPU_FILE = os.path.join(HOME, ".config/ollie/ai-processor-only")


def cpu_only(model):
    try:
        return model in open(CPU_FILE).read().split()
    except OSError:
        return False


def set_cpu_only(model):
    os.makedirs(os.path.dirname(CPU_FILE), exist_ok=True)
    with open(CPU_FILE, "a") as f:
        f.write(model + "\n")


_gpu = []


def gpu_ollama():
    """Is Ollama's graphics-chip version installed (Vulkan, CUDA or ROCm)?"""
    if not _gpu:
        _gpu.append(any(subprocess.run(["pacman", "-Q", p], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
                        for p in ("ollama-vulkan", "ollama-cuda", "ollama-rocm")))
    return _gpu[0]


def ollama_reason():
    """Why Ollama stopped, from its own log (and the system's, if it ran out of
    memory): one short line. The last part of its log goes in Ollie AI/Ollama log.txt."""
    log = subprocess.run(["sudo", "-n", "journalctl", "-u", "ollama", "-n", "150", "--no-pager", "-o", "cat"],
                         capture_output=True, text=True, timeout=30).stdout
    kern = subprocess.run(["sudo", "-n", "journalctl", "-k", "-n", "300", "--no-pager", "-o", "cat", "--since", "-15min"],
                          capture_output=True, text=True, timeout=30).stdout
    try:
        with open(os.path.join(FOLDER, "Ollama log.txt"), "w", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S") + "\n\n" + log + "\n--- system (out of memory?) ---\n" +
                    "\n".join(l for l in kern.splitlines() if re.search(r"out of memory|oom|killed process", l, re.I)))
    except OSError:
        pass
    if re.search(r"Out of memory: Killed process \d+ \((ollama|llama)", kern, re.I):
        return "the computer ran out of memory, so the system stopped it"
    hits = [l for l in log.splitlines() if re.search(r"out of memory|oom|cudaMalloc|vk::|vulkan.*(error|fail)|panic|signal|terminated|exit status|error", l, re.I)]
    return re.sub(r"\s+", " ", hits[-1])[-200:] if hits else ""


def unescape(x):
    """A JSON string's inside (maybe cut off in the middle of an escape) as text."""
    x = re.sub(r"\\(u[0-9a-fA-F]{0,3})?$", "", x)
    return re.sub(r'\\(u[0-9a-fA-F]{4}|["\\/bfnrt])', lambda m: chr(int(m.group(1)[1:], 16)) if m.group(1)[0] == "u"
                  else {"b": "\b", "f": "\f", "n": "\n", "r": "\r", "t": "\t"}.get(m.group(1), m.group(1)), x)


def text_app(t):
    """(name, html) of a make_app call written as text, even if it was cut off; or None."""
    if not re.search(r'"make_app"', t):
        return None
    name = re.search(r'"arguments"\s*:\s*\{\s*"name"\s*:\s*"((?:[^"\\]|\\.)*)"', t)
    html = re.search(r'"html"\s*:\s*"(.*)', t, re.S)
    if not html:
        return None
    body = re.sub(r'"\s*\}\s*\}?\s*\]?\s*(```|</tool_call>)?\s*$', "", html.group(1))
    code = unescape(body)
    if "<" not in code:
        return None
    # Cut off before its end: closed, so it still opens.
    low = code.lower()
    if "<script" in low and low.count("<script") > low.count("</script"):
        code += "\n</script>"
    if "<body" in low and "</body>" not in low:
        code += "\n</body>"
    if "<html" in low and "</html>" not in low:
        code += "\n</html>"
    return (unescape(name.group(1)) if name else "My App"), code


TOOLISH = re.compile(r'\s*(```(?:json)?\s*)?(<tool_call>\s*)?[\[{]\s*\{?\s*"(name|function)"')


def text_tool_calls(content):
    """Tool calls a brain wrote as text (Qwen sometimes does: {"name": "make_app",
    "arguments": {...}}, maybe in ```json or <tool_call>) instead of calling
    them: read as calls. [] if it is not that."""
    if not TOOLISH.match(content or ""):
        return []
    t = re.sub(r"^\s*```(?:json)?|```\s*$|</?tool_call>", "", content.strip()).strip()
    items = []
    try:
        d = json.loads(t, strict=False)
        items = d if isinstance(d, list) else [d]
    except ValueError:
        # (Not quite JSON, or cut off at the end (a long app): its name and HTML
        # are taken out, and what was cut off is closed.)
        app = text_app(t)
        if app:
            items = [{"name": "make_app", "arguments": {"name": app[0], "html": app[1]}}]
    calls = []
    for it in items:
        if not isinstance(it, dict):
            continue
        fn = it.get("function") if isinstance(it.get("function"), dict) else it
        name, args = fn.get("name"), fn.get("arguments", fn.get("parameters", {}))
        if isinstance(args, str):
            try:
                args = json.loads(args, strict=False)
            except ValueError:
                args = {}
        if name in {t["function"]["name"] for t in TOOLS}:
            calls.append({"function": {"name": name, "arguments": args if isinstance(args, dict) else {}}})
    return calls


# --- Pictures --------------------------------------------------------------------
PICTURE = re.compile(r"\.(png|jpe?g|webp|gif|bmp)$", re.I)


def sees(model):
    """Can this brain look at pictures? (Ollama says "vision".)"""
    return "vision" in (caps_of(model) or [])


def picture_b64(path):
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode()


def describe_pictures(model, paths, question):
    """A brain that can see describes the pictures (for one that can't)."""
    body = {"model": model, "stream": False, "keep_alive": 0, "options": {"num_ctx": 4096, "temperature": 0.2},  # (out of memory right after: room for the main brain)
            "messages": [{"role": "user", "images": [picture_b64(p) for p in paths],
                          "content": "Describe these pictures in detail for someone who can't see them: what is in them, where, the "
                                     "colours, and every word or number written in them. The person's question about them: " + question}]}
    if "thinking" in (caps_of(model) or []):
        body["think"] = False
    req = urllib.request.Request(API + "/api/chat", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=900) as r:
        return (json.load(r).get("message") or {}).get("content", "").strip()


class BrainStopped(Exception):
    """Ollama stopped before the brain answered (said kindly in the chat)."""


def warm(model, system="", tools_ok=False, wait=False):
    """Load the brain now, with the settings answers use, and read Ollie AI's
    instructions (Ollama keeps what it read): the first answer does not wait
    for either. It is kept loaded for an hour."""
    def go():
        try:
            body = chat_body(model, [{"role": "system", "content": system}] if system else [], tools_ok)
            body["stream"] = False
            body["options"]["num_predict"] = 1
            body.pop("think", None)
            req = urllib.request.Request(API + "/api/chat", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
            with OLLAMA_BUSY:
                urllib.request.urlopen(req, timeout=900).read()
        except Exception:
            pass
    if model and wait:
        go()
    elif model:
        threading.Thread(target=go, daemon=True).start()


def gguf_name(path):
    """The name a model file gets in Ollama: ollie-NAME (small letters, digits, -)."""
    base = re.sub(r"\.gguf$", "", os.path.basename(path), flags=re.I).lower()
    base = re.sub(r"^ollie-", "", base)
    return "ollie-" + (re.sub(r"[^a-z0-9.]+", "-", base).strip("-.")[:40] or "model")


BAD_FILE = os.path.join(HOME, ".config/ollie/ai-bad-models")  # model files Ollama could not take


def bad_files():
    try:
        return set(open(BAD_FILE).read().splitlines())
    except OSError:
        return set()


def add_gguf(f):
    """A model file found (an entry of found_gguf) into Ollama. A file it cannot
    take is remembered (with its size), so it is not tried again and again.
    One that came in parts (from a FAT32 USB drive) is joined first."""
    path, joined = f["path"], ""
    if f.get("parts"):
        cache = os.path.join(HOME, ".cache/ollie-ai")
        os.makedirs(cache, exist_ok=True)
        joined = path = os.path.join(cache, os.path.basename(f["path"]))
        try:
            with open(joined, "wb") as out:
                for p in f["parts"]:
                    with open(p, "rb") as src:
                        while True:
                            b = src.read(8 << 20)
                            if not b:
                                break
                            out.write(b)
        except OSError:
            if os.path.exists(joined):
                os.remove(joined)
            return False
    # Its Modelfile (saved with it by "Copy brains here"): how it talks, its settings.
    text = ""
    if f.get("modelfile"):
        try:
            text = open(f["modelfile"], encoding="utf-8").read()
        except OSError:
            text = ""
    lines = [l for l in text.splitlines() if not l.upper().startswith("FROM ")]
    mf = os.path.join(RUN, "ollie-ai-Modelfile-%d" % os.getpid())
    with open(mf, "w", encoding="utf-8") as out:
        out.write('FROM "%s"\n' % path.replace('"', '\\"') + "\n".join(lines) + "\n")
    try:
        ok = subprocess.run(["ollama", "create", f.get("name") or gguf_name(path), "-f", mf], stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, timeout=3600).returncode == 0
    except Exception:
        ok = False
    os.remove(mf)
    if joined and os.path.exists(joined):
        os.remove(joined)
    if not ok:
        os.makedirs(os.path.dirname(BAD_FILE), exist_ok=True)
        with open(BAD_FILE, "a") as out:
            out.write("%s|%d\n" % (f["path"], f["bytes"]))
    return ok


def ollama_names(wait=0):
    """The models Ollama has (waiting up to WAIT seconds for it to start), or None."""
    for i in range(max(1, wait // 3)):
        try:
            with urllib.request.urlopen(API + "/api/tags", timeout=3) as r:
                return [m.get("name", "") for m in json.load(r).get("models", [])]
        except Exception:
            if i < wait // 3 - 1:
                time.sleep(3)
    return None


def scan():
    """At each start (login): the folder, then every model file found in
    Downloads or Ollie AI/Brains is added to Ollama by itself. (Brains on a
    USB drive are shown in Ollie AI, to add if the person wants them.)"""
    make_folder()
    names = ollama_names(wait=180)
    if names is None:
        return
    for f in found_gguf(names, usb=False):
        add_gguf(f)
    # The brain in use, loaded into memory now (with the settings answers use,
    # and its instructions read): Ollie AI never waits for it. It stays loaded
    # until the computer is turned off (Brains: Free the memory gives it back).
    c = {}
    try:
        for line in open(CONF):
            k, _, v = line.strip().partition("=")
            c[k] = v
    except OSError:
        pass
    model = c.get("MODEL", "")
    if model and any(n == model or n == model + ":latest" for n in (ollama_names() or [])):
        ok = tools_ok_for(model)
        warm(model, system_for(c.get("SIZE", ""), ok), ok, wait=True)


# --- Brains on a USB drive --------------------------------------------------------
USB_DIR = "Ollie AI Brains"  # the folder on a USB drive
BRAINS_LABEL = "AI-BRAINS"  # a USB drive formatted for brains (ext4) is named this
PART = 3900 * 1024 * 1024  # FAT32 cannot hold a file of 4 GB or more: bigger ones go in parts


def yes(v):
    return v in (True, 1, "1")


def usb_drives():
    """The USB drives' parts that can hold files (mounted or not), not Ollie OS's own."""
    try:
        out = subprocess.run(["lsblk", "-J", "-b", "-o", "PATH,RM,HOTPLUG,TRAN,TYPE,FSTYPE,LABEL,SIZE,MOUNTPOINT,FSAVAIL"],
                             capture_output=True, text=True, timeout=5).stdout
        devs = json.loads(out).get("blockdevices", [])
    except Exception:
        return []
    drives = []

    def walk(d, usb):
        usb = usb or d.get("tran") == "usb" or yes(d.get("rm")) or yes(d.get("hotplug"))
        kids = d.get("children") or []
        fs, label, mp = d.get("fstype") or "", d.get("label") or "", d.get("mountpoint") or ""
        if (usb and not kids and fs in ("vfat", "exfat", "ntfs", "ntfs3", "ext4", "btrfs", "xfs")
                and not label.upper().startswith(("OLLIE", "ARCH")) and not mp.startswith(("/run/archiso", "/boot", "/efi"))
                and mp not in ("/", "/home", "/var")):
            free = d.get("fsavail")
            drives.append({"dev": d.get("path", ""), "label": label or os.path.basename(d.get("path", "")), "fs": fs,
                           "mount": mp, "free_gb": round(int(free) / 1e9, 1) if free else None,
                           "size_gb": round(int(d.get("size") or 0) / 1e9, 1)})
        for c in kids:
            walk(c, usb)
    for d in devs:
        walk(d, False)
    return drives


def usb_log(text):
    """What happened with the USB drive, in Ollie AI/USB drive log.txt (to find out why, if it goes wrong)."""
    try:
        with open(os.path.join(FOLDER, "USB drive log.txt"), "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + text + "\n")
    except OSError:
        pass


def mount_drive(dev):
    """Mounts a USB drive's part (as the person, like the file manager does; after
    formatting it can take a few seconds to be seen); its folder."""
    for i in range(10):
        r = subprocess.run(["udisksctl", "mount", "--no-user-interaction", "-b", dev], capture_output=True, text=True, timeout=60)
        mp = next((d["mount"] for d in usb_drives() if d["dev"] == dev), "")
        if mp:
            return mp
        usb_log("mount %s: %s" % (dev, (r.stderr or r.stdout).strip()))
        subprocess.run(["sudo", "-n", "udevadm", "trigger", "--settle", dev], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
        time.sleep(2)
    # (udisks would not: mounted by root, in /run/media/ollie-brains, then made the person's.)
    mp = "/run/media/ollie-brains"
    subprocess.run(["sudo", "-n", "mkdir", "-p", mp], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    r = subprocess.run(["sudo", "-n", "mount", dev, mp], capture_output=True, text=True, timeout=60)
    usb_log("mount %s as root: %s" % (dev, (r.stderr or "ok").strip()))
    if r.returncode == 0:
        subprocess.run(["sudo", "-n", "chown", "%d:%d" % (os.getuid(), os.getgid()), mp], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return mp
    return ""


def models_dir():
    """Where Ollama keeps its models (blobs and manifests: root's)."""
    cands = []
    try:
        env = subprocess.run(["systemctl", "show", "ollama", "-p", "Environment", "--value"], capture_output=True, text=True, timeout=5).stdout
        m = re.search(r"OLLAMA_MODELS=(\S+)", env)
        if m:
            cands.append(m.group(1))
    except Exception:
        pass
    for c in cands + ["/var/lib/ollama", "/var/lib/ollama/models", "/var/lib/ollama/.ollama/models", "/usr/share/ollama/.ollama/models"]:
        if subprocess.run(["sudo", "-n", "test", "-d", c + "/manifests"]).returncode == 0:
            return c
    # (Anywhere else Ollama might keep them.)
    out = subprocess.run(["sudo", "-n", "find", "/var/lib/ollama", "/usr/share/ollama", "/root/.ollama", "-maxdepth", "5", "-type", "d", "-name", "manifests"],
                         capture_output=True, text=True, timeout=60).stdout.split()
    return os.path.dirname(out[0]) if out else ""


def model_layer(base, name):
    """The model's weights in Ollama (a GGUF file among its blobs): (path, size), or None."""
    n, _, tag = name.partition(":")
    parts = n.split("/")
    if len(parts) == 1:
        parts = ["registry.ollama.ai", "library"] + parts
    elif len(parts) == 2:
        parts = ["registry.ollama.ai"] + parts
    out = subprocess.run(["sudo", "-n", "cat", os.path.join(base, "manifests", *parts, tag or "latest")], capture_output=True, timeout=10)
    try:
        layer = next(l for l in json.loads(out.stdout).get("layers", []) if l.get("mediaType") == "application/vnd.ollama.image.model")
        return os.path.join(base, "blobs", layer["digest"].replace(":", "-")), int(layer["size"])
    except Exception:
        return None


def file_name(name):
    """A model's name as a file name: qwen2.5-coder:14b -> qwen2.5-coder-14b."""
    return re.sub(r"[^A-Za-z0-9._-]+", "-", re.sub(r":latest$", "", name)).strip("-.") or "model"


def found_gguf(names, usb=True):
    """Model files not added to Ollama yet: in Downloads and Ollie AI/Brains
    (gguf files), and in the "Ollie AI Brains" folder of each USB drive
    (saved there by Copy brains here: whole, or in parts, with a Modelfile)."""
    found, bad = [], bad_files()

    def have(n):
        return n in names or n + ":latest" in names
    for d in (os.path.join(HOME, "Downloads"), BRAINS_DIR):
        try:
            for f in sorted(os.listdir(d)):
                p = os.path.join(d, f)
                if f.lower().endswith(".gguf") and os.path.isfile(p) and not have(gguf_name(p)) and "%s|%d" % (p, os.path.getsize(p)) not in bad:
                    found.append({"path": p, "file": f, "name": gguf_name(p), "bytes": os.path.getsize(p),
                                  "gb": round(os.path.getsize(p) / 1e9, 1), "usb": ""})
        except OSError:
            pass
    if not usb:
        return found
    for drive in usb_drives():
        d = os.path.join(drive["mount"], USB_DIR) if drive["mount"] else ""
        if not d or not os.path.isdir(d):
            continue
        files = sorted(os.listdir(d))
        for f in files:
            m = re.fullmatch(r"(.+)\.gguf(\.part0)?", f)
            if not m:
                continue
            base = os.path.join(d, m.group(1))
            parts = []
            if m.group(2):
                i = 0
                while os.path.isfile("%s.gguf.part%d" % (base, i)):
                    parts.append("%s.gguf.part%d" % (base, i))
                    i += 1
            size = sum(os.path.getsize(p) for p in parts) if parts else os.path.getsize(base + ".gguf")
            modelfile = base + ".Modelfile" if os.path.isfile(base + ".Modelfile") else ""
            name = gguf_name(base + ".gguf")
            if modelfile:
                n = re.search(r"^# ollie-name: (\S+)", open(modelfile, encoding="utf-8", errors="replace").read(), re.M)
                name = n.group(1) if n else name
            if have(name) or "%s|%d" % (base + ".gguf", size) in bad:
                continue
            found.append({"path": base + ".gguf", "file": m.group(1), "name": name, "bytes": size, "gb": round(size / 1e9, 1),
                          "usb": drive["label"], "parts": parts, "modelfile": modelfile})
    return found


# --- Kid-friendly words -------------------------------------------------------
def load_words():
    words = []
    try:
        for line in open(WORDS, encoding="utf-8"):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            for w in line.split():
                w = codecs.decode(w, "rot13").lower()
                words.append(re.escape(w[:-1]) + r"\w*" if w.endswith("*") else re.escape(w))
    except OSError:
        pass
    return re.compile(r"\b(" + "|".join(words) + r")\b", re.I) if words else None


BAD = load_words()


def clean(text):
    return BAD.sub(lambda m: "*" * len(m.group(0)), text) if BAD else text


# --- Files, apps ----------------------------------------------------------------
def inside_home(rel):
    """The person's own file for REL (relative to home, or absolute in it), or None:
    nothing hidden (.config, .mozilla ...), nothing outside the home folder."""
    rel = (rel or "").strip()
    if rel.startswith("~"):
        rel = rel[1:]
    p = os.path.realpath(os.path.join(HOME, rel.lstrip("/")) if not rel.startswith(HOME) else rel)
    if p != HOME and not p.startswith(HOME + os.sep):
        return None
    if any(part.startswith(".") for part in os.path.relpath(p, HOME).split(os.sep) if part not in ("", ".")):
        return None
    return p


def slug(name):
    s = re.sub(r"[^A-Za-z0-9 _-]", "", name or "").strip()[:40]
    return s or "My App"


def app_path(name):
    return os.path.join(APPS, slug(name) + ".html")


def launch(path):
    for cmd in (["/usr/local/bin/ollie-firefox", "--new-window", "file://" + path], ["xdg-open", path]):
        try:
            subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            return True
        except OSError:
            continue
    return False


def system_for(size, tools_ok):
    """Ollie AI's instructions for this brain (the same at the login load and in the window)."""
    s = SYSTEM if tools_ok else SYSTEM.split("Things you can do with your tools:")[0] + SYSTEM_NO_TOOLS
    return s + (GAME_MAKER if size == "games" else "")


def with_game_kit(html):
    """A game that uses the Ollie Game Kit gets it put inside (it works offline, and anywhere)."""
    if "OllieGame(" not in html or "function OllieGame" in html:
        return html
    try:
        kit = open(GAME_KIT, encoding="utf-8").read()
    except OSError:
        return html
    tag = "<script>\n" + kit + "\n</script>\n"
    m = re.search(r"<script", html, re.I)
    return html[:m.start()] + tag + html[m.start():] if m else html.replace("</body>", tag + "</body>") if "</body>" in html else html + tag


def save_app(name, html):
    html = with_game_kit(html)
    os.makedirs(APPS, exist_ok=True)
    path = app_path(name)
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)
    # In the apps menu too.
    apps_menu = os.path.join(HOME, ".local/share/applications")
    os.makedirs(apps_menu, exist_ok=True)
    key = re.sub(r"[^a-z0-9]+", "-", slug(name).lower()).strip("-") or "app"
    with open(os.path.join(apps_menu, "ollie-ai-app-" + key + ".desktop"), "w", encoding="utf-8") as f:
        f.write("[Desktop Entry]\nType=Application\nName=%s\nComment=Made by Ollie AI\nExec=/usr/local/bin/ollie-firefox --new-window \"file://%s\"\n"
                "Icon=ollie-ai\nCategories=Game;Education;\n" % (slug(name), path))
    launch(path)
    return path


def look_up(topic):
    """A topic's summary from Simple Wikipedia (else English Wikipedia). Only
    the topic goes to the internet."""
    import urllib.parse
    topic = (topic or "").strip()[:120]
    if not topic:
        return "Look up what? (Give a topic.)"
    ua = {"User-Agent": "OllieAI/2.2 (Ollie OS, a kids' computer system)"}
    for host in ("simple.wikipedia.org", "en.wikipedia.org"):
        try:
            q = urllib.parse.urlencode({"action": "query", "list": "search", "srsearch": topic, "srlimit": 1, "format": "json"})
            with urllib.request.urlopen(urllib.request.Request("https://%s/w/api.php?%s" % (host, q), headers=ua), timeout=10) as r:
                hits = json.load(r).get("query", {}).get("search", [])
            if not hits:
                continue
            title = hits[0]["title"]
            q = urllib.parse.urlencode({"action": "query", "prop": "extracts", "exintro": 1, "explaintext": 1, "redirects": 1,
                                        "titles": title, "format": "json"})
            with urllib.request.urlopen(urllib.request.Request("https://%s/w/api.php?%s" % (host, q), headers=ua), timeout=10) as r:
                pages = json.load(r).get("query", {}).get("pages", {})
            text = next(iter(pages.values()), {}).get("extract", "").strip()
            if text:
                return "%s (from %s):\n%s" % (title, host, text[:3500])
        except Exception:
            continue
    return "Could not look it up (is the internet off?). Answer from what you know, and say you could not check it."


def calculate(expr):
    """A sum worked out exactly (only numbers, + - * / ** % // and a few maths words: nothing else runs)."""
    import ast
    import math
    expr = (expr or "").replace("×", "*").replace("÷", "/").replace("^", "**").strip()[:200]
    names = {"sqrt": math.sqrt, "pi": math.pi, "e": math.e, "round": round, "abs": abs, "min": min, "max": max,
             "sin": math.sin, "cos": math.cos, "tan": math.tan, "log": math.log, "floor": math.floor, "ceil": math.ceil}
    ops = (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Constant, ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow, ast.Mod,
           ast.FloorDiv, ast.USub, ast.UAdd, ast.Call, ast.Name, ast.Load, ast.Tuple)
    try:
        tree = ast.parse(expr, mode="eval")
        for n in ast.walk(tree):
            if not isinstance(n, ops) or (isinstance(n, ast.Name) and n.id not in names) or \
                    (isinstance(n, ast.Constant) and not isinstance(n.value, (int, float))):
                return "Only numbers and maths can be worked out."
        for n in ast.walk(tree):
            if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Pow) and isinstance(n.right, ast.Constant) and abs(n.right.value) > 1000:
                return "That power is too big."
        v = eval(compile(tree, "<sum>", "eval"), {"__builtins__": {}}, names)
        if isinstance(v, float) and v.is_integer() and abs(v) < 1e15:
            v = int(v)
        return "%s = %s" % (expr, v)
    except ZeroDivisionError:
        return "You can't divide by zero."
    except Exception as e:
        return "Could not work it out: %s" % e


def run_tool(name, args):
    try:
        if name == "look_up":
            return look_up(args.get("topic", ""))
        if name == "calculate":
            return calculate(str(args.get("sum", args.get("expression", ""))))
        if name == "list_files":
            p = inside_home(args.get("folder", ""))
            if not p or not os.path.isdir(p):
                return "That folder is not there (or Ollie AI may not look in it)."
            items = sorted(e for e in os.listdir(p) if not e.startswith("."))[:150]
            return "\n".join((e + "/") if os.path.isdir(os.path.join(p, e)) else e for e in items) or "(empty)"
        if name == "find_files":
            want, found = (args.get("name") or "").lower(), []
            for root, dirs, files in os.walk(HOME):
                dirs[:] = [d for d in dirs if not d.startswith(".")]
                for f in files:
                    if want in f.lower():
                        found.append(os.path.relpath(os.path.join(root, f), HOME))
                        if len(found) >= 60:
                            return "\n".join(found)
            return "\n".join(found) or "No files with that name."
        if name == "read_file":
            p = inside_home(args.get("path", ""))
            if not p or not os.path.isfile(p):
                return "That file is not there (or Ollie AI may not look in it)."
            with open(p, "rb") as f:
                data = f.read(200000)
            if b"\0" in data[:4000]:
                return "That is not a text file (a picture, sound or program), so it can't be read as text."
            return data.decode("utf-8", "replace")[:20000]
        if name == "make_app":
            html = args.get("html") or ""
            if "<" not in html:
                return "The app needs its whole HTML file."
            path = save_app(args.get("name", "My App"), html)
            return "Saved as %s, put in the apps menu and opened." % os.path.relpath(path, HOME)
        if name == "open_app":
            path = app_path(args.get("name", ""))
            if not os.path.isfile(path):
                return "There is no app called that. These are there: " + ", ".join(list_apps()) or "none"
            launch(path)
            return "Opened."
        if name == "list_apps":
            return ", ".join(list_apps()) or "No apps made yet."
    except Exception as e:  # a tool that breaks tells the model, not the window
        return "That did not work: %s" % e
    return "There is no tool called %s." % name


def saved_chats():
    """The saved chats, newest first: id, title, when, the games made in it."""
    out = []
    try:
        files = sorted((f for f in os.listdir(CHATS) if f.endswith(".json") and not f.startswith(".")),
                       key=lambda f: os.path.getmtime(os.path.join(CHATS, f)), reverse=True)[:60]
    except OSError:
        return out
    for f in files:
        try:
            with open(os.path.join(CHATS, f), encoding="utf-8") as fh:
                head = fh.read(4000)
            title = re.search(r'"title": "((?:[^"\\]|\\.)*)"', head)
            apps = re.search(r'"apps": (\[[^\]]*\])', head)
            out.append({"id": f[:-5], "title": json.loads('"%s"' % title.group(1)) if title else "Chat",
                        "when": time.strftime("%b %d, %H:%M", time.localtime(os.path.getmtime(os.path.join(CHATS, f)))),
                        "apps": json.loads(apps.group(1)) if apps else []})
        except Exception:
            continue
    return out


def list_apps():
    try:
        return sorted(f[:-5] for f in os.listdir(APPS) if f.endswith(".html"))
    except OSError:
        return []


def make_folder():
    for d in (FOLDER, APPS, CHATS, BRAINS_DIR):
        os.makedirs(d, exist_ok=True)
    about = os.path.join(FOLDER, "About Ollie AI.txt")
    if not os.path.exists(about):
        with open(about, "w", encoding="utf-8") as f:
            f.write("Ollie AI: the chatbot that runs on this computer. Open it with the Windows key + A.\n\n"
                    "Apps   the apps and games it made (they are in the apps menu too)\n"
                    "Chats  every chat, so a grown-up can read them\n"
                    "Brains put AI model files (.gguf) here (or in Downloads): Ollie AI finds\n"
                    "       them at each start and each time it opens, and adds them to its\n"
                    "       Brains list by itself\n\n"
                    "Its brains (AI models) are in /var/lib/ollama; its Brains list can copy or move\n"
                    "them to a USB drive. It runs on this computer: what you type is not sent to the\n"
                    "internet. (To check a fact it can look a topic up on Simple Wikipedia: only the\n"
                    "topic is sent, like \u201cblue whale\u201d.)\n")


# --- Downloading the model (root) -----------------------------------------------
def pull(model, status):
    def say(t):
        tmp = status + ".new"
        with open(tmp, "w") as f:
            f.write(t + "\n")
        os.chmod(tmp, 0o644)
        os.replace(tmp, status)
    # The internet not there yet (Wi-Fi still connecting at the first start) or
    # gone for a moment: it waits and goes on where it stopped, for up to
    # about 20 minutes. A model the library does not have fails at once.
    last, problem = -1, ""
    for attempt in range(40):
        if attempt:
            say("%d Waiting for the internet to download Ollie AI's brain (try %d)..." % (max(3, last), attempt + 1))
            time.sleep(30)
        req = urllib.request.Request(API + "/api/pull", data=json.dumps({"model": model, "stream": True}).encode(),
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=600) as r:
                for line in r:
                    if not line.strip():
                        continue
                    d = json.loads(line)
                    if d.get("error"):
                        raise RuntimeError(d["error"])
                    if d.get("total") and d.get("completed") is not None:
                        pct = int(d["completed"] * 100 / d["total"])
                        if pct != last:
                            last = pct
                            say("%d Downloading Ollie AI's brain: %d%% of %.1f GB" % (max(3, pct), pct, d["total"] / 1e9))
                    elif d.get("status") == "success":
                        return 0
        except Exception as e:
            problem = str(e)
            if re.search(r"file does not exist|not found|manifest unknown", problem, re.I):
                say("ERROR Ollie AI's brain (%s) is not in the model library." % model)
                return 1
            continue
    say("ERROR The download could not finish (%s). Is the internet connected? Press Try again." % problem)
    return 1


# --- The chat ----------------------------------------------------------------------
class Chat:
    def __init__(self):
        self.lock = threading.Lock()
        self.messages = []          # what the window shows: {role, text, app?}
        self.history = [{"role": "system", "content": self.system()}]
        self.busy = False
        self.stop = False
        self.usb = {}
        self.doing, self.doing_since = "", 0   # what it is doing now (shown with how long), while busy
        self.question = None                    # a question it asks the person: {text, choices}
        self.chats, self.games = saved_chats(), list_apps()  # (the Chats page: saved chats, games made)
        self.attached = []                      # pictures to send with the next question (paths)
        self.answered, self.reply = threading.Event(), ""
        self.started = time.strftime("%Y-%m-%d %H-%M-%S")
        self.refresh_status()
        self.write()

    def tools_ok(self):
        return tools_ok_for(getattr(self, "model", ""))

    def warm(self):
        """The brain (and on Balanced or Smartest the teammate) loaded and ready."""
        warm(self.model, self.history[0]["content"] if self.history else "", self.tools_ok())
        if effort() != "fast":
            warm(self.teammate()[1])

    def add_files(self, entries):
        """Model files (found_gguf's entries) into Ollama, one by one (the Brains list shows which)."""
        for f in entries:
            self.adding = f["file"] + (" (from the USB drive)" if f.get("usb") else "")
            self.write()
            add_gguf(f)
        self.adding = ""
        self.refresh_status()
        self.write()

    def copy_brains(self, dev, move):
        """Every brain onto a USB drive's "Ollie AI Brains" folder (each one's
        weights as a .gguf file and its Modelfile); with MOVE, then deleted
        from this computer (only those copied whole). The drive is formatted
        first (ext4, named AI-BRAINS: it erases it; the window asked), unless
        it is already a drive formatted for brains."""
        def say(text, pct=None, done=False, error=False):
            self.usb = {"text": text, "pct": pct, "done": done, "error": error, "busy": not (done or error)}
            if pct is None or error or done:
                usb_log(("ERROR " if error else "") + text)
            self.write()
        try:
            drive = next((d for d in usb_drives() if d["dev"] == dev), None)
            if not drive:
                return say("That USB drive is not there any more.", error=True)
            if not (drive["fs"] == "ext4" and drive["label"] == BRAINS_LABEL):
                say("Formatting the USB drive %s (erasing it)" % drive["label"])
                if drive["mount"]:
                    subprocess.run(["udisksctl", "unmount", "--no-user-interaction", "-b", dev], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
                    if any(d["dev"] == dev and d["mount"] for d in usb_drives()):
                        subprocess.run(["sudo", "-n", "umount", dev], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
                    if any(d["dev"] == dev and d["mount"] for d in usb_drives()):
                        return say("The USB drive is in use (a file on it is open?). Close it and try again. Nothing was erased.", error=True)
                r = subprocess.run(["sudo", "-n", "mkfs.ext4", "-F", "-q", "-L", BRAINS_LABEL, dev], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, timeout=1800)
                usb_log("mkfs.ext4 %s: %s" % (dev, r.stderr.strip() or "ok"))
                if r.returncode:
                    return say("The USB drive could not be formatted: %s" % (r.stderr.strip().splitlines() or ["unknown"])[-1], error=True)
                subprocess.run(["sudo", "-n", "udevadm", "settle"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
                drive = next((d for d in usb_drives() if d["dev"] == dev), dict(drive, fs="ext4", label=BRAINS_LABEL, mount=""))
                drive["mount"] = ""
            say("Opening the USB drive " + drive["label"])
            mp = drive["mount"] or mount_drive(dev)
            if mp and not os.access(mp, os.W_OK):
                # (A fresh ext4 drive's top folder is root's: made the person's.)
                subprocess.run(["sudo", "-n", "chown", "%d:%d" % (os.getuid(), os.getgid()), mp], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if not mp:
                return say("The USB drive " + drive["label"] + " could not be opened.", error=True)
            say("Looking at the brains")
            base, names = models_dir(), ollama_names() or []
            usb_log("drive %s (%s, %s) at %s; Ollama's models in %r: %s" % (dev, drive["label"], drive["fs"], mp, base, ", ".join(names)))
            if not base:
                return say("Ollie AI could not find where Ollama keeps the brains. (See \u201cUSB drive log.txt\u201d in the Ollie AI folder.)", error=True)
            plan = []
            for n in names:
                layer = model_layer(base, n) if base else None
                if not layer:
                    continue
                try:
                    req = urllib.request.Request(API + "/api/show", data=json.dumps({"model": n}).encode(), headers={"Content-Type": "application/json"})
                    with urllib.request.urlopen(req, timeout=10) as r:
                        modelfile = json.load(r).get("modelfile", "")
                except Exception:
                    modelfile = ""
                plan.append((n, layer[0], layer[1], modelfile))
            if not plan:
                return say("There are no brains on this computer to copy%s." % (" (Ollama has: %s, but their files were not found)" % ", ".join(names) if names else ""), error=True)
            dest = os.path.join(mp, USB_DIR)
            os.makedirs(dest, exist_ok=True)
            split = drive["fs"] == "vfat"
            # Already on the drive (the same size): not copied again.
            def there(n, size):
                f = os.path.join(dest, file_name(n) + ".gguf")
                if os.path.isfile(f):
                    return os.path.getsize(f) == size
                parts, i = 0, 0
                while os.path.isfile("%s.part%d" % (f, i)):
                    parts += os.path.getsize("%s.part%d" % (f, i))
                    i += 1
                return i > 0 and parts == size
            todo = [x for x in plan if not there(x[0], x[2])]
            need = sum(x[2] for x in todo)
            free = __import__("shutil").disk_usage(mp).free
            if need + (64 << 20) > free:
                return say("The brains need %.1f GB and the USB drive %s has %.1f GB free. Use a bigger drive, or delete a brain first."
                           % (need / 1e9, drive["label"], free / 1e9), error=True)
            copied, total = 0, max(1, need)
            for n, blob, size, modelfile in plan:
                f = os.path.join(dest, file_name(n))
                mf = "# ollie-name: %s\n# (Ollie AI: this brain's settings. Its weights: %s.gguf)\n" % (n, file_name(n)) + "\n".join(
                    l for l in modelfile.splitlines() if not l.startswith("#") and not l.upper().startswith("FROM ")) + "\n"
                with open(f + ".Modelfile", "w", encoding="utf-8") as out:
                    out.write(mf)
                if (n, blob, size, modelfile) not in todo:
                    continue
                for old in [f + ".gguf"] + ["%s.gguf.part%d" % (f, i) for i in range(64)]:
                    if os.path.exists(old):
                        os.remove(old)
                cat = subprocess.Popen(["sudo", "-n", "cat", blob], stdout=subprocess.PIPE)
                written, part, out, last = 0, 0, None, 0
                try:
                    while True:
                        b = cat.stdout.read(8 << 20)
                        if not b:
                            break
                        while b:
                            if out is None:
                                out = open(("%s.gguf.part%d" % (f, part)) if split and size > PART else f + ".gguf", "wb")
                            room = (PART - written % PART) if split and size > PART else len(b)
                            out.write(b[:room])
                            written += len(b[:room])
                            b = b[room:]
                            if split and size > PART and written % PART == 0:
                                out.close()
                                out, part = None, part + 1
                        if copied + written - last > (128 << 20):
                            last = copied + written
                            say("Copying %s (%.1f of %.1f GB)" % (n, written / 1e9, size / 1e9), int(100 * (copied + written) / total))
                finally:
                    if out:
                        out.flush()
                        os.fsync(out.fileno())
                        out.close()
                    cat.wait()
                if written != size:
                    return say("Copying %s stopped (was the USB drive taken out?). Nothing was deleted." % n, error=True)
                copied += size
            say("Making sure it is all on the USB drive", 100)
            os.sync()
            gone = 0
            if move:
                for n, blob, size, _ in plan:
                    if there(n, size):
                        subprocess.run(["sudo", "-n", "/usr/local/bin/ollie-ai-setup", "remove-model", n], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                        gone += size
                self.refresh_status()
            gb = sum(x[2] for x in plan) / 1e9
            say(("Moved %d brains (%.1f GB) to %s: %.1f GB freed on this computer. To use one again, put the drive in and press Add."
                 if move else "Copied %d brains (%.1f GB) to %s. Put the drive in any Ollie OS computer and press Add to use them there.")
                % ((len(plan), gb, drive["label"], gone / 1e9) if move else (len(plan), gb, drive["label"])), done=True)
        except PermissionError as e:
            say("Ollie AI was not allowed to write on the USB drive (error 13: %s). Press Copy again: the drive is formatted for brains first. Nothing was deleted." % e.filename, error=True)
        except Exception as e:
            import traceback
            usb_log(traceback.format_exc())
            say("Something went wrong: %s. Nothing was deleted. (Details: \u201cUSB drive log.txt\u201d in the Ollie AI folder.)" % e, error=True)

    def teammate(self):
        """The teammate brain (size, model), when one is picked, downloaded and not the one in use."""
        try:
            size = open(TEAM_FILE).read().strip()
        except OSError:
            return "", ""
        if size.startswith("model:"):
            m = size[6:]
            if m != getattr(self, "model", "") and any(o["model"] == m for o in getattr(self, "others", [])):
                return m, m
            return "", ""
        b = getattr(self, "brains", {}).get(size)
        if not b or not b["downloaded"] or size == getattr(self, "size", "") or b["model"] == getattr(self, "model", ""):
            return "", ""  # (never itself)
        return size, b["model"]

    def system(self):
        if not hasattr(self, "model"):
            self.refresh_status()
        return system_for(self.size, self.tools_ok())

    def conf(self):
        c = {}
        try:
            for line in open(CONF):
                k, _, v = line.strip().partition("=")
                c[k] = v
        except OSError:
            pass
        return c

    def refresh_status(self):
        c = self.conf()
        mem = 0
        try:
            mem = int(next(l for l in open("/proc/meminfo") if l.startswith("MemTotal")).split()[1]) // 1048576 + 1
        except Exception:
            pass
        self.mem = mem
        self.model = c.get("MODEL", "")
        self.size = c.get("SIZE", "")
        self.on = bool(c.get("ON") or self.model)
        # A download: which brain, how far, or its error.
        down, getting = "", ""
        try:
            down = open(STATUS).read().strip()
        except OSError:
            pass
        try:
            getting = open(GETTING).read().strip()
        except OSError:
            pass
        self.download = {}
        if down and down != "DONE":
            if down.startswith("ERROR"):
                self.download = {"size": getting, "error": down[6:]}
            else:
                pct = down.split(" ", 1)
                self.download = {"size": getting, "pct": int(pct[0]) if pct[0].isdigit() else 0, "text": pct[1] if len(pct) > 1 else down}
        # Which brains are downloaded (Ollama's list).
        names, sizes, self.server = [], {}, False
        try:
            with urllib.request.urlopen(API + "/api/tags", timeout=3) as r:
                tags = json.load(r).get("models", [])
            names = [m.get("name", "") for m in tags]
            sizes = {m.get("name", ""): m.get("size", 0) for m in tags}
            self.server = True
        except Exception:
            pass
        def has(m):
            return any(n == m or n == m + ":latest" for n in names)
        self.brains = {}
        for k, (model, need, gb) in SIZES.items():
            got = next((m for m in CANDIDATES[k] if has(m)), "")
            self.brains[k] = {"model": got or model, "mem": need, "gb": gb, "downloaded": bool(got), "fits": mem >= need}
        # Scanned each time: every other model Ollama has (pulled by hand, or
        # added from a file), and model files not added yet.
        known = {m for c in CANDIDATES.values() for m in c}
        self.others = [{"model": re.sub(r":latest$", "", n), "gb": round(sizes.get(n, 0) / 1e9, 1)} for n in names
                       if re.sub(r":latest$", "", n) not in known]
        self.found = found_gguf(names)
        self.drives = usb_drives()
        self.in_memory = sorted((loaded() or {}).keys()) if self.server else []
        self.note = ""
        if not self.on:
            self.status = "notsetup"            # (turned off at the first start, or older Ollie OS)
        elif self.model and self.server and has(self.model):
            self.status = "ready"               # (a download of another brain may be going on)
        elif not self.server and not self.download:
            self.status = "noserver"
        else:
            self.status = "pick"                # no brain in use yet: the brains list

    def write(self):
        if not hasattr(self, "mem"):
            self.refresh_status()
        with self.lock:
            st = {"status": self.status, "note": self.note, "busy": self.busy, "doing": self.doing, "doing_since": self.doing_since, "question": self.question, "attached": [os.path.basename(p) for p in self.attached], "in_memory": getattr(self, "in_memory", []), "chats": getattr(self, "chats", []), "games": getattr(self, "games", []), "chat_id": self.started, "model": getattr(self, "model", ""),
                  "size": getattr(self, "size", ""), "mem": getattr(self, "mem", 0), "messages": self.messages,
                  "brains": getattr(self, "brains", {}), "download": getattr(self, "download", {}),
                  "team": self.teammate()[0], "others": getattr(self, "others", []), "found": getattr(self, "found", []),
                  "adding": getattr(self, "adding", ""), "effort": effort(),
                  "drives": getattr(self, "drives", []), "usb": getattr(self, "usb", {})}
        tmp = STATE + ".new"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(st, f)
        os.replace(tmp, STATE)

    def save(self):
        """The chat, in Ollie AI/Chats: to read (.txt) and to open again and go on
        with (.json: everything, the games' code too). Saved after each answer."""
        if not self.messages:
            return
        os.makedirs(CHATS, exist_ok=True)
        with open(os.path.join(CHATS, self.started + ".txt"), "w", encoding="utf-8") as f:
            for m in self.messages:
                f.write(("You: " if m["role"] == "user" else "Ollie AI: ") + m["text"] + "\n\n")
        apps = []
        for m in self.history:
            for c in m.get("tool_calls") or []:
                a = c.get("function", {}).get("arguments") or {}
                if c.get("function", {}).get("name") == "make_app" and isinstance(a, dict) and a.get("name"):
                    apps.append(slug(a["name"]))
        for m in self.messages:
            t = re.search(r"Made the app \u201c(.+?)\u201d", m.get("text", ""))
            if t:
                apps.append(t.group(1))
        title = next((m["text"] for m in self.messages if m["role"] == "user"), "Chat")
        chat = {"title": re.sub(r"\s+", " ", title)[:80], "started": self.started, "apps": list(dict.fromkeys(apps)),
                "messages": self.messages, "history": [{k: v for k, v in m.items() if k not in ("images", "pictures")} for m in self.history[1:]]}
        tmp = os.path.join(CHATS, ".%s.json.new" % self.started)
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(chat, f)
        os.replace(tmp, os.path.join(CHATS, self.started + ".json"))
        self.chats, self.games = saved_chats(), list_apps()

    def open_chat(self, cid):
        """A saved chat, back in the window, to go on with."""
        path = os.path.join(CHATS, cid + ".json")
        if self.busy or "/" in cid or not os.path.isfile(path):
            return
        self.save()
        try:
            chat = json.load(open(path, encoding="utf-8"))
        except (OSError, ValueError):
            return
        with self.lock:
            self.started = cid
            self.messages = chat.get("messages", [])
            self.history = [{"role": "system", "content": self.system()}] + chat.get("history", [])
        self.write()

    def delete_chat(self, cid):
        if "/" in cid or cid == self.started:
            return
        for ext in (".json", ".txt"):
            try:
                os.remove(os.path.join(CHATS, cid + ext))
            except OSError:
                pass
        self.chats = saved_chats()
        self.write()

    def new(self):
        self.save()
        with self.lock:
            self.messages, self.history = [], [{"role": "system", "content": self.system()}]
            self.started = time.strftime("%Y-%m-%d %H-%M-%S")
        self.write()
        self.warm()

    def ask(self, text):
        if self.busy or not text.strip():
            return
        self.refresh_status()
        if self.status != "ready":
            self.write()
            return
        with self.lock:
            pics, self.attached = self.attached, []
            self.messages.append({"role": "user", "text": text, **({"images": pics} if pics else {})})
            self.history.append({"role": "user", "content": text, **({"pictures": pics} if pics else {})})
            self.busy, self.stop = True, False
        self.write()
        threading.Thread(target=self.answer, daemon=True).start()

    def attach(self, path):
        """A picture for the next question (from the picker, or dropped on the window)."""
        path = os.path.realpath(path)
        if os.path.isfile(path) and PICTURE.search(path) and os.path.getsize(path) < 25_000_000 and path not in self.attached:
            self.attached = (self.attached + [path])[-4:]
            self.write()

    def pick_picture(self):
        r = subprocess.run(["kdialog", "--title", "A picture for Ollie AI", "--getopenfilename", os.path.join(HOME, "Pictures") if os.path.isdir(os.path.join(HOME, "Pictures")) else HOME,
                            "Pictures (*.png *.jpg *.jpeg *.webp *.gif *.bmp)"], capture_output=True, text=True)
        if r.returncode == 0 and r.stdout.strip():
            self.attach(r.stdout.strip())

    def look_at_pictures(self):
        """The question's pictures, ready for the brain: sent as they are to a
        brain that can see; else a brain that can see describes them, in words."""
        q = self.history[-1]
        pics = [p for p in q.pop("pictures", []) if os.path.isfile(p)]
        if not pics:
            return
        if sees(self.model):
            self.do("Looking at your picture")
            q["images"] = [picture_b64(p) for p in pics]
            return
        names = ollama_names() or []
        seer = next((m for m in CANDIDATES["medium"] + [re.sub(r":latest$", "", n) for n in names]
                     if any(n == m or n == m + ":latest" for n in names) and sees(m)), "")
        if not seer:
            q["content"] += ("\n\n(Ollie OS: the person shared %d picture(s), but this brain can't see pictures and no brain that can "
                             "is downloaded. Tell them kindly, and that Medium (Gemma 4) can see pictures: download it in Brains.)" % len(pics))
            return
        self.do("Looking at your picture with %s (%s can't see pictures)" % (seer, NAMES[self.size] if self.size in SIZES else self.model))
        try:
            what = describe_pictures(seer, pics, q["content"])
        except Exception as e:
            what = "(could not look at it: %s)" % e
        q["content"] += "\n\n(Ollie OS: the person shared %d picture(s). Another brain looked at them; what they show:)\n%s" % (len(pics), what)

    def forget_pictures(self):
        """After the answer: the pictures leave the chat's memory (answers stay quick)."""
        for m in self.history:
            if m.pop("images", None):
                m["content"] += "\n(The picture was shown above.)"

    def do(self, what):
        """What Ollie AI is doing now (the window shows it, with the seconds since)."""
        if what != self.doing:
            self.doing, self.doing_since = what, int(time.time() * 1000)
            self.write()

    def ask_person(self, who, text, choices):
        """A question to the person (with buttons for the choices); waits for the answer."""
        choices = [str(c).strip()[:60] for c in (choices or []) if str(c).strip()][:4]
        with self.lock:
            self.messages.append({"role": "assistant", "text": text.strip() or "Can you tell me more?", "who": who, "asks": True})
            self.question = {"text": text.strip(), "choices": choices}
            self.answered.clear()
        self.do("Waiting for your answer")
        while not self.answered.wait(0.3):
            if self.stop:
                with self.lock:
                    self.question = None
                return ""
        with self.lock:
            self.question = None
            self.messages.append({"role": "user", "text": self.reply})
        self.write()
        return self.reply

    def answer(self):
        try:
            self.look_at_pictures()
            question = self.history[-1]["content"]
            # Teamwork: the teammate brain checks the answer and makes it better.
            # (With a teammate, each answer says which brain wrote it.)
            # (Not on Fastest: a second brain makes each answer wait for it.)
            tsize, tmodel = self.teammate() if effort() != "fast" else ("", "")
            me = (self.model if self.size not in SIZES else NAMES[self.size]) if tmodel else ""
            made, text = self.turn(self.model, self.history, me, self.tools_ok())
            # Smartest: an app it made is checked against everything asked for,
            # and what is missing or broken is fixed, before it is done.
            # (Only when the app fits in the chat memory twice: it is read, then
            # written again. Too big: the brain can't, and would not listen.)
            if made and effort() == "smart" and not self.stop and len(made[1]) / 3.5 * 2 + 3000 < chat_memory(self.model):
                self.phase = "Checking the app against everything you asked for, then fixing what is missing"
                self.history.append({"role": "user", "content": (
                    "(Ollie OS, not the person:) Check the app you just made against EVERYTHING the person asked for. "
                    "First list, in one short line each, what is missing or doesn't work (bugs, features asked for, things that "
                    "can't be reached). Then make the complete fixed version of the whole app, with the same name%s. If it is "
                    "already complete and works, just say so in one sentence.") % (" (make_app)" if self.tools_ok() else " (one ```html block)")})
                try:
                    made2, text2 = self.turn(self.model, self.history, me, self.tools_ok())
                finally:
                    self.phase = ""
                made, text = made2 or made, text2 or text
            if tmodel and not self.stop and (text or made):
                ask = "The person asked:\n%s\n\nYour teammate (Ollie AI's %s brain) answered:\n%s" % (question, me, text)
                if made:
                    ask += "\n\nYour teammate made the app \u201c%s\u201d. Its code:\n```html\n%s\n```" % (made[0], made[1][:12000])
                ok = tools_ok_for(tmodel)
                history = [{"role": "system", "content": TEAM + (TEAM_TOOLS if ok else TEAM_NO_TOOLS)}, {"role": "user", "content": ask}]
                self.do("The teammate is checking the answer")
                _, ttext = self.turn(tmodel, history, (NAMES[tsize] if tsize in SIZES else tsize) + " (teammate)", ok)
                if ttext:
                    self.history.append({"role": "assistant", "content": "(My teammate, the %s brain, added:) %s" % (tsize, ttext)})
        except Exception as e:
            with self.lock:
                self.messages.append({"role": "assistant", "text": str(e) if isinstance(e, BrainStopped) else "Oops, something went wrong: %s" % e})
        self.forget_pictures()
        with self.lock:
            self.busy, self.doing, self.question = False, "", None
            # (Empty answers are not shown.)
            self.messages = [m for m in self.messages if m["text"].strip() or m.get("app")]
        self.save()
        self.write()

    def turn(self, model, history, who, tools_ok):
        """One brain answers (using tools, in rounds), shown as messages from WHO.
        Returns (the app it made: (name, html) or None, its answer's text)."""
        made, text = None, ""
        for _ in range(8):  # each round: the model talks, asks, or uses tools and goes on
            if self.stop:
                break
            with self.lock:
                self.messages.append({"role": "assistant", "text": "", "who": who})
                shown = self.messages[-1]
            content, calls = self.stream(shown, model, history, tools_ok)
            if self.stop:
                break
            if not calls and tools_ok:
                calls = text_tool_calls(content)  # (written as text: done all the same)
                with self.lock:
                    if calls:
                        shown["text"] = ""
                    elif TOOLISH.match(content):
                        shown["text"] = clean(content)  # (not a call after all: shown as it is)
            history.append({"role": "assistant", "content": content, **({"tool_calls": calls} if calls else {})})
            if not calls and not tools_ok:
                # A model without tools asks for files with one line.
                q = re.fullmatch(r"\s*ASK:\s*(.+?)\s*", content, re.S)
                if q:
                    bits = [b.strip() for b in q.group(1).split("|")]
                    with self.lock:
                        self.messages.remove(shown)
                    reply = self.ask_person(who, bits[0], bits[1:])
                    if self.stop:
                        break
                    history.append({"role": "user", "content": reply})
                    continue
                m = re.fullmatch(r"\s*(LIST|FIND|READ|LOOKUP|CALC):\s*(.*?)\s*", content)
                if m:
                    kind, what = m.group(1), m.group(2)
                    name, args = {"LIST": ("list_files", {"folder": what}), "FIND": ("find_files", {"name": what}),
                                  "READ": ("read_file", {"path": what}), "LOOKUP": ("look_up", {"topic": what}),
                                  "CALC": ("calculate", {"sum": what})}[kind]
                    self.do({"LOOKUP": "Looking up \u201c%s\u201d on Wikipedia" % what, "CALC": "Working out %s" % what}.get(kind, "Looking at your files"))
                    result = run_tool(name, args)
                    with self.lock:
                        shown["text"] = "_" + {"LIST": "Looked in %s", "FIND": "Looked for \u201c%s\u201d", "READ": "Read %s",
                                               "LOOKUP": "Looked up \u201c%s\u201d", "CALC": "Worked out %s"}[kind] % (what or "the home folder") + "_"
                    history.append({"role": "user", "content": "(Ollie OS: here is what %s %s gave. Now answer the person.)\n%s" % (kind, what, result)})
                    self.write()
                    continue
            if not calls:
                text = shown["text"]
                break
            for c in calls:
                fn = c.get("function", {})
                args = fn.get("arguments") or {}
                if isinstance(args, str):
                    try:
                        args = json.loads(args)
                    except ValueError:
                        args = {}
                self.do({"make_app": "Saving and opening the app \u201c%s\u201d" % slug(args.get("name", "")), "open_app": "Opening an app",
                         "read_file": "Reading %s" % args.get("path", ""), "list_files": "Looking in %s" % (args.get("folder") or "your home folder"),
                         "find_files": "Looking for \u201c%s\u201d" % args.get("name", ""), "list_apps": "Looking at the apps",
                         "look_up": "Looking up \u201c%s\u201d on Wikipedia" % args.get("topic", ""),
                         "calculate": "Working out %s" % args.get("sum", "")}.get(fn.get("name"), "Working"))
                if fn.get("name") == "ask_person":
                    with self.lock:
                        if not shown["text"].strip():
                            self.messages.remove(shown)
                    reply = self.ask_person(who, args.get("question", ""), args.get("choices"))
                    history.append({"role": "tool", "content": "The person answered: " + (reply or "(nothing)")})
                    shown = {"text": ""}  # (its bubble is gone: the next words get a new one)
                    continue
                result = run_tool(fn.get("name", ""), args)
                if fn.get("name") == "make_app":
                    made = (slug(args.get("name", "")), args.get("html", ""))
                with self.lock:
                    note = {"make_app": "Made the app \u201c%s\u201d" % slug(args.get("name", "")), "open_app": "Opened an app",
                            "read_file": "Read %s" % args.get("path", ""), "list_files": "Looked in %s" % (args.get("folder") or "the home folder"),
                            "find_files": "Looked for \u201c%s\u201d" % args.get("name", ""), "list_apps": "Looked at the apps",
                            "look_up": "Looked up \u201c%s\u201d" % args.get("topic", ""), "calculate": "Worked out %s" % args.get("sum", "")}.get(fn.get("name"), "")
                    if note:
                        shown["text"] = (shown["text"] + "\n\n" if shown["text"] else "") + "_" + note + "_"
                history.append({"role": "tool", "content": result})
            self.write()
        # An app written in the answer instead of with the tool: a button makes
        # it an app (a model without tools: made and opened now).
        last = self.messages[-1] if self.messages else None
        if last and not made and TOOLISH.match(last["text"]):
            app = text_app(last["text"])  # (a make_app call left as text: the button makes it)
            if app:
                last["app"] = app[1]
        if last and not made and not last.get("app"):
            m = re.search(r"```html\s*(.*?)```", last["text"], re.S | re.I)
            if m and "<" in m.group(1):
                last["app"] = m.group(1)
                if not tools_ok:
                    title = re.search(r"<title>(.*?)</title>", m.group(1), re.S | re.I)
                    name = title.group(1).strip() if title else "My App"
                    save_app(name, m.group(1))
                    made = (slug(name), m.group(1))
                    last["text"] += "\n\n_Made the app and opened it_"
        return made, text

    def stream(self, shown, model, history, tools_ok):
        body = chat_body(model, history, tools_ok)
        # While waiting for the first word: what it is doing.
        mem = loaded()
        who_name = (NAMES[self.size] if model == self.model and self.size in SIZES else model)
        ready = mem is None or any(n == model or n == model + ":latest" for n in mem)
        if not shown["text"]:
            with self.lock:
                shown["text"] = ("*Reading your question\u2026*" if ready else "*Loading the brain into memory (once; it can take a minute)\u2026*")
        need = next((SIZES[k][2] + 1.5 for k in SIZES if model in CANDIDATES[k]), 0)  # (the brain, and its chat memory)
        free = free_gb()
        if getattr(self, "phase", ""):
            self.do(self.phase)
        else:
            self.do(("Reading" if ready else "Loading %s into the computer's memory (RAM: %s%.1f GB free), then reading" % (who_name, "needs about %.0f GB, " % need if need else "", free))
                + (" your question" if model == self.model else " the answer")
                + (". Not enough RAM is free: close other apps (like Firefox) or use a smaller brain. (Space on a drive or USB drive doesn't help: a brain runs in RAM.)"
                   if not ready and need and free < need else "")
                + (" Ollie OS is running from its USB drive, so its files (and the brains) are kept in RAM too: install it on a drive for more."
                   if not ready and need and free < need and live_in_ram() else ""))
        waiting = shown["text"]
        # (If the brain is being loaded early right now: wait for it, not load it twice.)
        with OLLAMA_BUSY:
            pass
        content, calls = "", []
        attempt = 0
        # What is tried when Ollama keeps stopping, in turn: its safe settings
        # (no flash attention or 8-bit chat memory: they make it stop on some
        # graphics chips and with some brains), then the brain on the processor.
        fixes = ([] if os.path.exists("/etc/ollie/ai-safe") else ["safe"]) + (["cpu"] if gpu_ollama() and not cpu_only(model) else [])
        while True:
            try:
                content, calls = self.stream_once(shown, model, body, waiting)
                break
            except (ConnectionError, http.client.HTTPException, urllib.error.URLError, TimeoutError) as e:
                # Ollama stopped or dropped the connection: the brain ran out of
                # memory, or Ollama's graphics-chip version crashed. Before any
                # words: start Ollama again and try again; then try the brain
                # on the processor (remembered: it is steady there).
                attempt += 1
                if self.stop or shown["text"] not in ("", waiting) or (attempt >= 2 and not fixes):
                    detail = ""
                    if isinstance(e, urllib.error.HTTPError):
                        try:
                            detail = json.loads(e.read() or b"{}").get("error", "")
                        except Exception:
                            pass
                    why = detail or ollama_reason() or str(e)
                    with self.lock:
                        if shown["text"] == waiting:
                            shown["text"] = ""
                    raise BrainStopped("The %s brain stopped before it finished answering. Ollama said: \u201c%s\u201d.\n\n"
                                       "This computer has %.1f GB of memory (RAM) free now; space on a drive or USB drive doesn't help, a brain runs in RAM. Close other apps (like Firefox), press "
                                       "\u26a1 Fastest, or use a smaller brain (Medium or Small) in Brains, then ask again. "
                                       "(Ollama's log is in the Ollie AI folder: \u201cOllama log.txt\u201d.)"
                                       % (who_name, why, free_gb()))
                fix = fixes.pop(0) if attempt >= 2 else ""
                if fix == "safe":
                    self.do("Ollama keeps stopping: switching to its safe settings (remembered), then trying again")
                    subprocess.run(["sudo", "-n", "/usr/local/bin/ollie-ai-setup", "tune", "safe"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
                elif fix == "cpu":
                    set_cpu_only(model)
                    body = chat_body(model, history, tools_ok)
                    self.do("%s kept stopping on the graphics chip: trying it on the processor (slower, but steady)" % who_name)
                else:
                    self.do("Ollama stopped before answering; starting it again and trying again")
                if not ollama_up(5):
                    subprocess.run(["sudo", "-n", "systemctl", "restart", "ollama"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
                    ollama_up(60)
                time.sleep(2)
        if not content:
            with self.lock:
                if shown["text"] == waiting or shown["text"].startswith("*Thinking"):
                    shown["text"] = ""
        return content, calls

    def stream_once(self, shown, model, body, waiting):
        req = urllib.request.Request(API + "/api/chat", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
        content, calls, last_write = "", [], 0.0
        with urllib.request.urlopen(req, timeout=900) as r:
            for line in r:
                if self.stop:
                    break
                if not line.strip():
                    continue
                d = json.loads(line)
                if d.get("error"):
                    if re.search(r"memory|runner|terminated|killed|stopped", d["error"], re.I):
                        raise ConnectionError(d["error"])
                    raise RuntimeError(d["error"])
                msg = d.get("message", {})
                if msg.get("thinking") and not content and shown["text"] in ("", waiting):
                    with self.lock:
                        shown["text"] = "*Thinking it over\u2026*"
                    self.do("Thinking it over")
                if msg.get("content"):
                    content += msg["content"]
                    if re.match(r"\s*(ASK|LIST|FIND|READ|LOOKUP|CALC):", content):
                        continue  # (a question or a look at files: not shown as it is written)
                    if TOOLISH.match(content):
                        # A tool call written as text (often a whole app): not shown
                        # as code; what it is making, and how far it is.
                        app = re.search(r'"arguments"\s*:\s*\{\s*"name"\s*:\s*"([^"]*)"', content)
                        lines = content.count("\\n") + content.count("\n")
                        if time.time() - last_write > 0.3:
                            with self.lock:
                                shown["text"] = "*Writing the app \u201c%s\u201d\u2026 (%d lines so far)*" % (app.group(1), lines) if app else "*Working on it\u2026*"
                            self.do("Writing the app's code (%d lines)" % lines if app else "Getting ready")
                            self.write()
                            last_write = time.time()
                        continue
                    with self.lock:
                        shown["text"] = clean(re.sub(r"<think>.*?(</think>|$)", "", content, flags=re.S).strip())
                    if time.time() - last_write > 0.05:  # (new words shown about 20 times a second)
                        code = re.search(r"```html(.*)$", content, re.S)
                        self.do("Writing the app's code (%d lines)" % code.group(1).count("\n") if code and "```" not in code.group(1)
                                else "Writing the answer")
                        self.write()
                        last_write = time.time()
                calls += msg.get("tool_calls") or []
                if d.get("done"):
                    break
        return content, calls


def main():
    if len(sys.argv) >= 4 and sys.argv[1] == "--pull":
        sys.exit(pull(sys.argv[2], sys.argv[3]))
    make_folder()
    if len(sys.argv) >= 2 and sys.argv[1] in ("--folder", "--scan"):
        if sys.argv[1] == "--scan":
            scan()
        return
    # Ollama's settings for this computer (less memory per brain), once.
    subprocess.run(["sudo", "-n", "/usr/local/bin/ollie-ai-setup", "tune"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
    chat = Chat()
    if chat.status == "ready":  # (loading the brain now: the first answer comes sooner)
        chat.warm()
    # Model files found since the last start: added by themselves.
    if chat.server and any(not f["usb"] for f in chat.found):
        threading.Thread(target=chat.add_files, args=([f for f in chat.found if not f["usb"]],), daemon=True).start()
    env = dict(os.environ, QT_FORCE_STDERR_LOGGING="1", QT_MESSAGE_PATTERN="%{message}",
               QT_LOGGING_RULES="qml.debug=true;js.debug=true;default.debug=true", QML_XHR_ALLOW_FILE_READ="1")
    ui = subprocess.Popen(["qml6", QML, "--", "state=" + STATE], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env, text=True)

    def tick():  # the download's progress, Ollama starting: shown as they change
        while ui.poll() is None:
            time.sleep(1.5)
            if not chat.busy:
                before = (chat.status, chat.model, json.dumps(chat.download), json.dumps(chat.brains), json.dumps(chat.others), json.dumps(chat.found), json.dumps(chat.drives))
                chat.refresh_status()
                if (chat.status, chat.model, json.dumps(chat.download), json.dumps(chat.brains), json.dumps(chat.others), json.dumps(chat.found), json.dumps(chat.drives)) != before:
                    if chat.model != before[1] and before[1]:
                        chat.new()  # (another brain: a new chat, with its own instructions)
                    else:
                        chat.write()
    threading.Thread(target=tick, daemon=True).start()

    for line in ui.stdout:
        i = line.find("OLLIE-AI ")
        if i < 0:
            continue
        cmd, _, rest = line[i + 9:].rstrip("\n").partition(" ")
        if cmd == "ask":
            chat.ask(json.loads(rest) if rest.startswith('"') else rest)
        elif cmd == "new":
            chat.new()
        elif cmd == "stop":
            chat.stop = True
        elif cmd == "open-chat":
            chat.open_chat(json.loads(rest) if rest.startswith('"') else rest)
        elif cmd == "delete-chat":
            chat.delete_chat(json.loads(rest) if rest.startswith('"') else rest)
        elif cmd == "play":
            # A game made before: opened (in Ollie AI/Apps).
            name = json.loads(rest) if rest.startswith('"') else rest
            if os.path.isfile(app_path(name)):
                launch(app_path(name))
        elif cmd == "free-memory":
            # The brains out of memory (RAM) now, for a big game; loaded again at the next question.
            for m in list((loaded() or {}).keys()):
                try:
                    req = urllib.request.Request(API + "/api/generate", data=json.dumps({"model": m, "keep_alive": 0}).encode(),
                                                 headers={"Content-Type": "application/json"})
                    urllib.request.urlopen(req, timeout=60).read()
                except Exception:
                    pass
            chat.refresh_status()
            chat.write()
        elif cmd == "pick-picture":
            threading.Thread(target=chat.pick_picture, daemon=True).start()
        elif cmd == "attach":
            chat.attach(json.loads(rest) if rest.startswith('"') else rest)
        elif cmd == "unattach" and rest.isdigit():
            chat.attached = [p for i, p in enumerate(chat.attached) if i != int(rest)]
            chat.write()
        elif cmd == "answer" and chat.question is not None:
            # The person's answer to Ollie AI's question (typed, or a choice pressed).
            chat.reply = (json.loads(rest) if rest.startswith('"') else rest).strip()[:500]
            if chat.reply:
                chat.answered.set()
        elif cmd == "app" and rest.isdigit():
            m = chat.messages[int(rest)] if int(rest) < len(chat.messages) else None
            if m and m.get("app"):
                title = re.search(r"<title>(.*?)</title>", m["app"], re.S | re.I)
                save_app(title.group(1).strip() if title else "My App", m["app"])
        elif cmd == "folder":
            subprocess.Popen(["dolphin", FOLDER], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        elif cmd == "effort" and rest in EFFORTS:
            # How hard it thinks: Fastest, Balanced or Smartest.
            os.makedirs(os.path.dirname(EFFORT_FILE), exist_ok=True)
            open(EFFORT_FILE, "w").write(rest + "\n")
            chat.write()
            # (Every Speed uses the same loaded brain: nothing is loaded again.)
        elif cmd == "team":
            # Teamwork: a second brain checks and improves each answer.
            os.makedirs(os.path.dirname(TEAM_FILE), exist_ok=True)
            if rest in SIZES or (rest.startswith("model:") and re.fullmatch(r"model:[\w.:/-]{1,80}", rest)):
                open(TEAM_FILE, "w").write(rest + "\n")
            elif os.path.exists(TEAM_FILE):
                os.remove(TEAM_FILE)
            chat.refresh_status()
            chat.write()
        elif cmd in ("use-model", "remove-model") and re.fullmatch(r"[\w.:/-]{1,80}", rest):
            # Another model Ollama has (scanned): use it, or delete it.
            subprocess.run(["sudo", "-n", "/usr/local/bin/ollie-ai-setup", cmd, rest], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            old = chat.model
            chat.refresh_status()
            if chat.model != old and old:
                chat.new()
            else:
                chat.write()
        elif cmd == "add" and any(f["path"] == rest for f in chat.found):
            # A model file found (on this computer or a USB drive): into Ollama.
            threading.Thread(target=chat.add_files, args=([f for f in chat.found if f["path"] == rest],), daemon=True).start()
        elif cmd in ("usb-copy", "usb-move") and any(d["dev"] == rest for d in chat.drives) and not chat.usb.get("busy"):
            # Every brain onto a USB drive (and, to move them, then off this computer).
            chat.usb = {"busy": True, "text": "Starting"}
            threading.Thread(target=chat.copy_brains, args=(rest, cmd == "usb-move"), daemon=True).start()
        elif cmd == "usb-ok":
            chat.usb = {}
            chat.write()
        elif cmd in ("get", "use", "remove", "on", "retry"):
            # The brains: download one, use one, delete one; turn Ollie AI on; try again.
            if cmd == "retry":
                cmd, rest = "get", (chat.download.get("size") or chat.conf().get("SIZE", ""))
            args = ["yes"] if cmd == "on" else [cmd, rest]
            if cmd == "on" or rest in SIZES:
                subprocess.run(["sudo", "-n", "systemd-run", "--quiet", "--no-block", "--unit=ollie-ai-%s-%d-%d" % (cmd, os.getpid(), int(time.time())),
                                "/usr/local/bin/ollie-ai-setup"] + args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                time.sleep(1.5)
                old = chat.model
                chat.refresh_status()
                if chat.model != old and old:
                    chat.new()
                else:
                    chat.write()
        elif cmd == "quit":
            ui.terminate()
            break
    chat.save()


if __name__ == "__main__":
    main()
