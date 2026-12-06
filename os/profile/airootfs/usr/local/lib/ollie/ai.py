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
import codecs
import json
import os
import re
import subprocess
import sys
import threading
import time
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
SIZES = {"small": ("phi4-mini", 8, 2.5), "medium": ("gemma4:e4b", 12, 5), "large": ("qwen2.5-coder:14b", 16, 9)}
# Each brain's models (the first the model library has is downloaded).
CANDIDATES = {"small": ["phi4-mini"], "medium": ["gemma4:e4b", "gemma3n:e4b"], "large": ["qwen2.5-coder:14b"]}
GETTING = "/run/ollie-ai-download-size"
# Models Ollama cannot give tools to: they ask for files with a line of text
# (LIST: / FIND: / READ:), and an app they write in an ```html block is made
# and opened by itself.
NO_TOOLS = ("gemma",)  # Gemma 3 and 4

SYSTEM_NO_TOOLS = """
How you use files and make apps (you have no tools, so you do it like this):
- To look at the person's files, answer with ONLY one line and nothing else: "LIST: folder" (like LIST: Documents), "FIND: name" or "READ: path" (like READ: Documents/story.txt). You will be told what is there, then you answer the person.
- To make an app or game, write the whole app as ONE complete HTML file inside a single ```html code block. It is saved, put in the apps menu and opened by itself. After the code, say in one or two sentences what it does."""

SYSTEM = """You are Ollie AI, the helper built into Ollie OS, a computer system for kids made by a kid.
You run on this computer itself, not on the internet.
Rules you always follow:
- The person you talk to may be a child. Be kind, cheerful, patient and honest. Use simple words and short answers unless asked for more.
- Keep everything kid-friendly: no violence, scary or gross details, no swearing, nothing romantic or adult, nothing about drugs, alcohol or weapons, nothing dangerous to try. If asked for any of that, say kindly that you can't help with that and suggest something fun instead.
- Never ask for or keep personal information (full name, address, school, phone, passwords). If someone is sad, scared or being hurt, tell them kindly to talk to a grown-up they trust.
- If you don't know something, say so. Don't make things up.
Things you can do with your tools:
- list_files, find_files and read_file: look at the person's files when they ask (their Desktop, Documents, Downloads, Pictures and other folders).
- make_app: build a small app or game as ONE complete HTML file (HTML, CSS and JavaScript together, no internet needed, big buttons, bright colours, fun to use). It is saved, added to the apps menu and opened. Use it whenever someone asks you to make, build or code an app, game, tool or page.
- open_app: open an app you made before. list_apps: see them.
When you make an app, write all of its code in the make_app call, then tell the person in one or two sentences what it does and how to play."""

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
EFFORTS = {"fast": 8192, "balanced": 16384, "smart": 32768}  # its memory of the chat (tokens)
FAST_NOTE = ("\n\nBe quick: answer in one to three short sentences, unless the person asks for more, "
             "for a list or for an app or game (then make the whole thing).")


def effort():
    try:
        e = open(EFFORT_FILE).read().strip()
    except OSError:
        e = ""
    return e if e in EFFORTS else "fast"


def warm(model):
    """Load the model now (and keep it loaded an hour), so the first answer does not wait for it."""
    def go():
        try:
            req = urllib.request.Request(API + "/api/generate", data=json.dumps({"model": model, "keep_alive": "60m"}).encode(),
                                         headers={"Content-Type": "application/json"})
            urllib.request.urlopen(req, timeout=600).read()
        except Exception:
            pass
    if model:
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


def add_gguf(path):
    """A model file into Ollama (as ollie-NAME). A file it cannot take is
    remembered (with its size), so it is not tried again and again."""
    mf = os.path.join(RUN, "ollie-ai-Modelfile-%d" % os.getpid())
    with open(mf, "w") as f:
        f.write('FROM "%s"\n' % path.replace('"', '\\"'))
    try:
        ok = subprocess.run(["ollama", "create", gguf_name(path), "-f", mf], stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, timeout=1800).returncode == 0
    except Exception:
        ok = False
    os.remove(mf)
    if not ok:
        os.makedirs(os.path.dirname(BAD_FILE), exist_ok=True)
        with open(BAD_FILE, "a") as f:
            f.write("%s|%d\n" % (path, os.path.getsize(path)))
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
    Downloads or Ollie AI/Brains is added to Ollama by itself."""
    make_folder()
    names = ollama_names(wait=180)
    if names is None:
        return
    for f in found_gguf(names):
        add_gguf(f["path"])


def found_gguf(names):
    """Model files in Downloads and Ollie AI/Brains not added to Ollama yet."""
    found, bad = [], bad_files()
    for d in (os.path.join(HOME, "Downloads"), BRAINS_DIR):
        try:
            for f in sorted(os.listdir(d)):
                p = os.path.join(d, f)
                if (f.lower().endswith(".gguf") and os.path.isfile(p) and gguf_name(p) not in names and gguf_name(p) + ":latest" not in names
                        and "%s|%d" % (p, os.path.getsize(p)) not in bad):
                    found.append({"path": p, "file": f, "gb": round(os.path.getsize(p) / 1e9, 1)})
        except OSError:
            pass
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


def save_app(name, html):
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


def run_tool(name, args):
    try:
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
                    "Its brain (the AI model) is in /var/lib/ollama. It runs on this computer:\n"
                    "nothing you type is sent to the internet.\n")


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
        self.started = time.strftime("%Y-%m-%d %H-%M")
        self.refresh_status()
        self.write()

    def tools_ok(self):
        return tools_ok_for(getattr(self, "model", ""))

    def add_files(self, paths):
        """Model files into Ollama, one by one (the Brains list shows which)."""
        for path in paths:
            self.adding = os.path.basename(path)
            self.write()
            add_gguf(path)
        self.adding = ""
        self.refresh_status()
        self.write()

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
        if not b or not b["downloaded"] or size == getattr(self, "size", ""):
            return "", ""
        return size, b["model"]

    def system(self):
        if not hasattr(self, "model"):
            self.refresh_status()
        if self.tools_ok():
            return SYSTEM
        return SYSTEM.split("Things you can do with your tools:")[0] + SYSTEM_NO_TOOLS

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
            st = {"status": self.status, "note": self.note, "busy": self.busy, "model": getattr(self, "model", ""),
                  "size": getattr(self, "size", ""), "mem": getattr(self, "mem", 0), "messages": self.messages,
                  "brains": getattr(self, "brains", {}), "download": getattr(self, "download", {}),
                  "team": self.teammate()[0], "others": getattr(self, "others", []), "found": getattr(self, "found", []),
                  "adding": getattr(self, "adding", ""), "effort": effort()}
        tmp = STATE + ".new"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(st, f)
        os.replace(tmp, STATE)

    def save(self):
        if not self.messages:
            return
        os.makedirs(CHATS, exist_ok=True)
        with open(os.path.join(CHATS, self.started + ".txt"), "w", encoding="utf-8") as f:
            for m in self.messages:
                f.write(("You: " if m["role"] == "user" else "Ollie AI: ") + m["text"] + "\n\n")

    def new(self):
        self.save()
        with self.lock:
            self.messages, self.history = [], [{"role": "system", "content": self.system()}]
            self.started = time.strftime("%Y-%m-%d %H-%M")
        self.write()
        warm(self.model)
        warm(self.teammate()[1])

    def ask(self, text):
        if self.busy or not text.strip():
            return
        self.refresh_status()
        if self.status != "ready":
            self.write()
            return
        with self.lock:
            self.messages.append({"role": "user", "text": text})
            self.history.append({"role": "user", "content": text})
            self.busy, self.stop = True, False
        self.write()
        threading.Thread(target=self.answer, daemon=True).start()

    def answer(self):
        try:
            question = self.history[-1]["content"]
            # Teamwork: the teammate brain checks the answer and makes it better.
            # (With a teammate, each answer says which brain wrote it.)
            tsize, tmodel = self.teammate()
            me = (self.model if self.size not in SIZES else self.size.capitalize()) if tmodel else ""
            made, text = self.turn(self.model, self.history, me, self.tools_ok())
            if tmodel and not self.stop and (text or made):
                ask = "The person asked:\n%s\n\nYour teammate (Ollie AI's %s brain) answered:\n%s" % (question, me, text)
                if made:
                    ask += "\n\nYour teammate made the app \u201c%s\u201d. Its code:\n```html\n%s\n```" % (made[0], made[1][:12000])
                ok = tools_ok_for(tmodel)
                history = [{"role": "system", "content": TEAM + (TEAM_TOOLS if ok else TEAM_NO_TOOLS)}, {"role": "user", "content": ask}]
                _, ttext = self.turn(tmodel, history, (tsize.capitalize() if tsize in SIZES else tsize) + " (teammate)", ok)
                if ttext:
                    self.history.append({"role": "assistant", "content": "(My teammate, the %s brain, added:) %s" % (tsize, ttext)})
        except Exception as e:
            with self.lock:
                self.messages.append({"role": "assistant", "text": "Oops, something went wrong: %s" % e})
        with self.lock:
            self.busy = False
            # (Empty answers are not shown.)
            self.messages = [m for m in self.messages if m["text"].strip() or m.get("app")]
        self.save()
        self.write()

    def turn(self, model, history, who, tools_ok):
        """One brain answers (using tools, in rounds), shown as messages from WHO.
        Returns (the app it made: (name, html) or None, its answer's text)."""
        made, text = None, ""
        for _ in range(6):  # each round: the model talks, or uses tools and goes on
            with self.lock:
                self.messages.append({"role": "assistant", "text": "", "who": who})
                shown = self.messages[-1]
            content, calls = self.stream(shown, model, history, tools_ok)
            if self.stop:
                break
            history.append({"role": "assistant", "content": content, **({"tool_calls": calls} if calls else {})})
            if not calls and not tools_ok:
                # A model without tools asks for files with one line.
                m = re.fullmatch(r"\s*(LIST|FIND|READ):\s*(.*?)\s*", content)
                if m:
                    kind, what = m.group(1), m.group(2)
                    name, args = {"LIST": ("list_files", {"folder": what}), "FIND": ("find_files", {"name": what}),
                                  "READ": ("read_file", {"path": what})}[kind]
                    result = run_tool(name, args)
                    with self.lock:
                        shown["text"] = "_" + {"LIST": "Looked in %s", "FIND": "Looked for \u201c%s\u201d", "READ": "Read %s"}[kind] % (what or "the home folder") + "_"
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
                result = run_tool(fn.get("name", ""), args)
                if fn.get("name") == "make_app":
                    made = (slug(args.get("name", "")), args.get("html", ""))
                with self.lock:
                    note = {"make_app": "Made the app \u201c%s\u201d" % slug(args.get("name", "")), "open_app": "Opened an app",
                            "read_file": "Read %s" % args.get("path", ""), "list_files": "Looked in %s" % (args.get("folder") or "the home folder"),
                            "find_files": "Looked for \u201c%s\u201d" % args.get("name", ""), "list_apps": "Looked at the apps"}.get(fn.get("name"), "")
                    if note:
                        shown["text"] = (shown["text"] + "\n\n" if shown["text"] else "") + "_" + note + "_"
                history.append({"role": "tool", "content": result})
            self.write()
        # An app written in the answer instead of with the tool: a button makes
        # it an app (a model without tools: made and opened now).
        last = self.messages[-1] if self.messages else None
        if last and not made:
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
        body = {"model": model, "messages": history, "stream": True,
                "options": {"num_ctx": EFFORTS[effort()], "temperature": 0.6}, "keep_alive": "60m"}
        if effort() == "fast" and history and history[0]["role"] == "system":
            body["messages"] = [{"role": "system", "content": history[0]["content"] + FAST_NOTE}] + history[1:]
        if tools_ok:
            body["tools"] = TOOLS
        # Thinking out loud first (Gemma 4, Qwen 3...): only on Smartest. It is
        # what makes them slow. (Only models that can think take "think".)
        caps = caps_of(model)
        if ("thinking" in caps) if caps is not None else model.startswith(("qwen3", "gemma4")):
            body["think"] = effort() == "smart"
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
                    raise RuntimeError(d["error"])
                msg = d.get("message", {})
                if msg.get("thinking") and not content and not shown["text"]:
                    with self.lock:
                        shown["text"] = "*Thinking it over\u2026*"
                    self.write()
                if msg.get("content"):
                    content += msg["content"]
                    with self.lock:
                        shown["text"] = clean(re.sub(r"<think>.*?(</think>|$)", "", content, flags=re.S).strip())
                    if time.time() - last_write > 0.12:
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
    chat = Chat()
    if chat.status == "ready":  # (loading the brain now: the first answer comes sooner)
        warm(chat.model)
        warm(chat.teammate()[1])
    # Model files found since the last start: added by themselves.
    if chat.server and chat.found:
        threading.Thread(target=chat.add_files, args=([f["path"] for f in chat.found],), daemon=True).start()
    env = dict(os.environ, QT_FORCE_STDERR_LOGGING="1", QT_MESSAGE_PATTERN="%{message}",
               QT_LOGGING_RULES="qml.debug=true;js.debug=true;default.debug=true", QML_XHR_ALLOW_FILE_READ="1")
    ui = subprocess.Popen(["qml6", QML, "--", "state=" + STATE], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env, text=True)

    def tick():  # the download's progress, Ollama starting: shown as they change
        while ui.poll() is None:
            time.sleep(1.5)
            if not chat.busy:
                before = (chat.status, chat.model, json.dumps(chat.download), json.dumps(chat.brains), json.dumps(chat.others), json.dumps(chat.found))
                chat.refresh_status()
                if (chat.status, chat.model, json.dumps(chat.download), json.dumps(chat.brains), json.dumps(chat.others), json.dumps(chat.found)) != before:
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
        elif cmd == "add" and rest.lower().endswith(".gguf") and os.path.isfile(rest):
            # A model file found on this computer: into Ollama, as ollie-NAME.
            threading.Thread(target=chat.add_files, args=([rest],), daemon=True).start()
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
