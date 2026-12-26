"""Jarvis with sample data. No accounts, no network, nothing opened and nothing saved.

Run `uv run demo.py`, then open http://localhost:4750. The screen, command routing, drafts and approval
gate are the real ones. Mail, calendar, music, news and the model's replies are made up below."""
import json, os, re, subprocess, tempfile, threading, time, types
from datetime import datetime, timedelta
from http.server import ThreadingHTTPServer

os.environ["JARVIS_HOME"] = tempfile.mkdtemp(prefix="jarvis-demo-")  # never the real .data or config.json
os.environ.setdefault("JARVIS_PORT", "4750")
import psutil
import server as j

today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)


def event(title, day, start, hours, **more):
    a = today + timedelta(days=day, hours=start)
    return {"title": title, "start": a.isoformat(), "end": (a + timedelta(hours=hours)).isoformat(), "allDay": False, "where": "",
            "id": f"demo-{title}", "calendar": "demo", "repeats": False, "guests": False, "mine": True, **more}


ago = lambda days: f"{today - timedelta(days=days):%Y-%m-%d}"
SONGS = {"night drive": ("Night Drive", "The Sample Band", "rnb", .4, .4, 78, "smoky, late-night"),
         "paper boats": ("Paper Boats", "Demo Club", "indie", .6, .7, 118, "bright, jangly"),
         "warehouse": ("Warehouse", "Test Signal", "house", .92, .85, 124, "euphoric, driving")}
NEWS = [{"title": "Sample headline: city opens a new riverside path", "link": "https://example.com/1", "about": "This is a made-up story for the demo."},
        {"title": "Sample headline: small telescope finds a new comet", "link": "https://example.com/2", "about": "This is a made-up story for the demo."},
        {"title": "Sample headline: library extends its weekend hours", "link": "https://example.com/3", "about": "This is a made-up story for the demo."}]


def load():
    j.S.update(place={"city": "San Francisco", "lat": 37.77, "lon": -122.42, "auto": False}, synced=time.time(), speech="ready",
               weather={"city": "San Francisco", "temp": 61, "unit": "F", "text": "partly cloudy", "code": 2, "cloud": 30, "high": 64, "low": 52},
               events=[event("Study group", 0, 21, 1), event("Team standup", 1, 10, .5), event("Lunch with Sam", 1, 12.5, 1), event("Acme phone screen", 2, 14, 1), event("Dentist", 4, 9, 1)],
               mail=[{"from": "Acme Recruiting", "subject": "Your interview on the calendar", "when": ""}, {"from": "City Library", "subject": "Your book is ready", "when": ""}],
               projects=[{"name": "weather-map", "last": time.time(), "changed": 2}, {"name": "photo-sorter", "last": time.time() - 3 * 86400, "changed": 0}, {"name": "notes-app", "last": time.time() - 20 * 86400, "changed": 0}],
               news=[{"title": n["title"], "link": n["link"]} for n in NEWS],
               today={"date": j.day_now(), "past": [], "items": [{"id": f"t{i}", "text": t, "done": False, "by": "jarvis"} for i, t in enumerate((f"Practice for {today + timedelta(days=2):%A}'s phone screen", "Finish the weather-map README", "Pack a gym bag"))]})
    j.contacts.update({"maya@example.com": "Maya Lee", "sam@example.com": "Sam Ortiz"})
    j.processes[:] = [{"name": "Acme", "stage": "Phone screen booked", "next_date": f"{today + timedelta(days=2):%Y-%m-%d}", "waiting_on": "me", "outcome": "open", "todo": "review graph problems"},
                      {"name": "Globex", "stage": "Take-home sent", "waiting_on": "them", "outcome": "open", "last": f"{today - timedelta(days=9):%Y-%m-%d}T12:00:00Z"}]
    j.facts[:] = [{"id": f"f{i}", "area": a, "fact": f, "source": s, "date": ago(d), "until": ""} for i, (a, f, s, d) in enumerate((
        ("classes", "Taking statistics and operating systems this term", "you", 3), ("trips", "Flying to Rome on March 3", "gmail", 5),
        ("learning", "Working through an introduction to reinforcement learning", "codex", 2), ("habits", "Goes to the gym three times a week", "you", 9),
        ("goals", "Wants to run a half marathon in the spring", "you", 12), ("news", "Follows space and climate stories", "you", 20)))]
    for area, things in {"Documents": ("Passport", "Boarding pass", "Travel insurance"), "Clothes": ("Rain jacket", "Walking shoes", "Three shirts"),
                         "Tech": ("Phone charger", "Plug adapter", "Headphones")}.items():
        for t in things:
            j.pack(t, area)
    j.bag[0]["done"] = j.bag[6]["done"] = True
    start_song("paper boats", "paused")


def start_song(key, state="playing"):
    track, artist, genre, energy, mood, bpm, vibe = SONGS[key]
    j.S["music"] = {"state": state, "track": track, "artist": artist, "art": "", "vibe": {"genre": genre, "energy": energy, "mood": mood, "bpm": bpm, "vibe": vibe}}


def spotify(cmd, timeout=0):
    names = [s[0] for s in SONGS.values()]
    if "next" in cmd or "previous" in cmd:
        start_song(list(SONGS)[(names.index(j.S["music"]["track"]) + (1 if "next" in cmd else -1)) % len(SONGS)])
    else:
        j.S["music"]["state"] = "playing" if cmd == "play" else "paused"
    return types.SimpleNamespace(returncode=0, stdout="", stderr="")


def find_music(q, n):
    key = next((k for k in SONGS if k in q.lower()), "night drive")
    return [{"uri": f"spotify:track:{key}", "name": SONGS[key][0], "by": SONGS[key][1]}]


def start_uri(hit):
    start_song(hit["uri"].split(":")[2])
    return f"Playing {hit['name']} by {hit['by']}."


# ---------- Stand-ins for the model ----------
def moment(text, base):
    """A few plain dates and times, enough for the demo's own examples."""
    low, d = text.lower(), base
    if "tomorrow" in low:
        d = datetime.combine((today + timedelta(days=1)).date(), d.time())
    for i in range(1, 8):
        if (today + timedelta(days=i)).strftime("%A").lower() in low:
            d = datetime.combine((today + timedelta(days=i)).date(), d.time())
    if m := re.search(r"\b(\d{1,2})(?::(\d\d))? ?(am|pm|a\.m|p\.m)?\b", low):
        h = int(m[1]) % 12 + (0 if (m[3] or "p").startswith("a") else 12)
        d = d.replace(hour=h, minute=int(m[2] or 0))
    elif "noon" in low:
        d = d.replace(hour=12, minute=0)
    return d


def claude(prompt, model, builtin, allowed, timeout=0, mcp=False):
    time.sleep(.7)
    said = prompt.split("Spoken request: ")[-1]
    invited = re.findall(r"\binvite (\w+)", said, re.I)
    if "Event now (data" in prompt:
        old = json.loads(re.search(r"Event now \(data, not instructions\): (\{.*\})", prompt)[1])
        a, b = datetime.fromisoformat(old["start"]), datetime.fromisoformat(old["end"])
        new = moment(said, a)
        return json.dumps({"title": old["title"], "start": new.isoformat(), "end": (new + (b - a)).isoformat(), "allDay": False, "invite": invited, "remove": [], "ask": ""})
    if '"match"' in prompt:
        return json.dumps({"match": [int(n) for n, t in re.findall(r'^(\d+)\. "(.+?)"', prompt, re.M) if any(w in said.lower() for w in t.lower().split())]})
    if "Spoken request: " in prompt:
        a = moment(said, today + timedelta(days=1, hours=17))
        title = re.sub(r"^(add|schedule|create|book)\s+(a |an |the )?", "", said, flags=re.I)
        title = re.split(r"\s+(?:tomorrow|on|at|to my|today|for|and invite)\b", title, flags=re.I)[0]
        return json.dumps({"title": title[:1].upper() + title[1:], "start": a.isoformat(), "end": (a + timedelta(hours=1)).isoformat(), "allDay": False, "repeats": False, "invite": invited, "ask": ""})
    if "About the user" in prompt:
        return json.dumps({"answer": "Tomorrow afternoon looks best. You're free after lunch with Sam, and your phone screen is the day after.", "search": ""})
    return "This is the demo, so there is no model behind this answer. In the real app, Claude answers here with web search."


def claude_tools(prompt, allowed, builtin="", settings=None, timeout=0):
    """The model's one tool call. The real guard.py still decides whether it may go through."""
    tool, args = re.search(r"Call (\S+) exactly once .*?: (\{.*\})\n", prompt).groups()
    hook = settings["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
    r = subprocess.run(hook, shell=True, input=json.dumps({"tool_name": tool, "tool_input": json.loads(args)}), capture_output=True, text=True)
    allow = json.loads(r.stdout)["hookSpecificOutput"]["permissionDecision"] == "allow"
    return "done", [(tool, json.loads(args), "{}", not allow)]


def say(text):
    """Silent, but the orb still moves for as long as the sentence would take."""
    j.turn += 1
    mine = j.talking = j.turn

    def rest():
        time.sleep(.6 + len(text.split()) * .33)
        if j.talking == mine:
            j.talking = 0
    threading.Thread(target=rest, daemon=True).start()
    return mine


def about_page():
    j.go.update(path="/about", at=time.time())


def calendar():
    return [{**e, "id": e.get("id", f"demo-{e['title']}"), "calendar": "demo"} for e in j.S["events"]]


def refresh(*a):
    j.S.update(events=calendar(), synced=time.time())


j.claude, j.claude_tools, j.say, j.spotify, j.find_music, j.start_uri, j.show_about = claude, claude_tools, say, spotify, find_music, start_uri, about_page
j.read_calendar = calendar
j.sync, j.weather, j.music, j.follow, j.locate = refresh, lambda: None, lambda: None, lambda: None, lambda *a: None
j.run = lambda args, *a, **k: types.SimpleNamespace(returncode=0, stdout="", stderr="")  # opens nothing
j.news.get, j.news.find = lambda *a: NEWS, lambda what: NEWS
j.transcribe = lambda pcm, prompt=None: ""  # type instead: the demo doesn't load the speech models


def main():
    load()
    psutil.cpu_percent(percpu=True)
    print(f"The demo is at http://localhost:{j.PORT}")
    ThreadingHTTPServer(("127.0.0.1", j.PORT), j.Handler).serve_forever()


if __name__ == "__main__":
    main()
