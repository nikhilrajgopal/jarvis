"""Routing checks. Nothing is opened: every system call is replaced."""
import re, types
from datetime import datetime, timedelta
import server as j

calls = []
j.run = lambda a, *k, **kw: calls.append(a) or types.SimpleNamespace(returncode=0, stdout="", stderr="")
real_ask, j.ask = j.ask, lambda q: calls.append(["ask", q])
real_music = j.music
real_sync = j.sync
j.sync = j.music = lambda *a: None
j.CFG["projects"] = "/p"
t = (datetime.now() + timedelta(days=1)).replace(hour=10, minute=0, second=0, microsecond=0)
j.S.update(projects=[{"name": "weather-map"}, {"name": "photo-sorter"}], mail=[], weather=None, job=None,
           events=[{"title": "Phone screen", "start": t.isoformat(), "end": (t + timedelta(hours=1)).isoformat(), "allDay": False, "where": ""}])


def check(text, reply=None, call=None, source="Mac"):
    calls.clear()
    r, s = j.command(text)
    assert s == source, (text, r, s)
    assert reply is None or reply in r, (text, r)
    assert call is None or any(call in " ".join(c) for c in calls), (text, calls)


check("Hey Jarvis, open Spotify.", "Opening Spotify", "open -a Spotify")
check("open chrome", "Google Chrome")
check("Open Gmail", "gmail", "mail.google.com")
check("open photo sorter", "photo-sorter in Cursor", "/p/photo-sorter")
for said in ("open ChatGPT", "open chat gpt", "Open chat GPT.", "open chat g p t"):
    check(said, "Opening ChatGPT", "open -a ChatGPT"); assert "Atlas" not in str(calls)
for said in ("open WhatsApp", "open whats app", "open what's app", "open WhatsApp messages"):
    check(said, "Opening WhatsApp", "open -a WhatsApp")
for said in ("open VS Code", "open vscode", "open V.S. Code", "open Visual Studio Code"):
    check(said, "Opening VS Code", "open -b com.microsoft.VSCode")
check("open zzzqqq", "can't find")
check("search for jazz & blues", "Searching", "q=jazz+%26+blues")
check("pause the music", "Paused", "to pause")
check("Next song.", "Skipped", "next track")
check("what's on my calendar tomorrow?", "Phone screen at 10 AM", source="calendar")
check("What’s next?", "Phone screen, tomorrow", source="calendar")
check("what's on my calendar today", "Nothing", source="calendar")
check("any new email", "No unread", source="mail")
check("what time is it?", "It's")
check("help me prepare for a phone screen", source="Claude")
check("play devil's advocate on my idea", source="Claude")
check('open x"; rm -rf ~', "can't find")

# Briefing: when it triggers
import briefing as b

p = b.Presence(1000)
no, yes = (lambda: False), (lambda: True)
assert not p.returned(1005, 1, no)                      # working normally
assert not p.returned(1005 + b.AWAY + 60, 2000, no)     # still away
assert not p.returned(1005 + b.AWAY + 90, 1, yes)       # at the login screen
assert p.returned(1005 + b.AWAY + 120, 1, no)           # back
assert not p.returned(1005 + b.AWAY + 123, 1, no)       # only once

# Briefing: what it says
now = datetime(2026, 12, 24, 22, 45)
ev = lambda title, start, end: {"title": title, "start": start, "end": end, "allDay": False, "where": ""}
evs = [ev("Chapter", "2026-12-27T19:00:00", "2026-12-27T20:00:00"), ev("Phone Screen Acme", "2026-12-29T10:00:00", "2026-12-29T11:00:00")]
text, talk = b.rundown(evs, [], "", now)
assert text == "No unread mail. Nothing else today. Next is Chapter, Sunday at 7 PM. Your Phone Screen Acme is Tuesday at 10 AM." and talk is evs[1], text
assert "one unread email, from Sam" in b.rundown(evs, [{"from": "Sam"}], "", now)[0]
assert b.rundown(evs, [], "offline", now) == ("I couldn't check your calendar and mail just now.", None)
assert b.busy(evs, datetime(2026, 12, 29, 10, 30)) and not b.busy(evs, now)

# Practice only starts from a yes to the offer
check("yes", source="Claude"); assert j.practice is None
j.offer = ("Phone Screen Acme", __import__("time").time())
check("Yes, please.", source="Claude"); assert j.practice[0] == "Phone Screen Acme"
check("stop the practice", "over"); assert j.practice is None
j.remember = j.CFG.__setitem__
j.CFG["voice"] = "butler"
check("change your voice", "deep voice")
check("switch to the synthetic voice", "synthetic")
check("Use butler voice.", "butler")
j.give_briefing = lambda: calls.append(["briefing"])
check("I'm home", "")

# Music and calendar requests
import json, subprocess, sys, tempfile
import actions as x

j.background = lambda q, work: (calls.append(["job", q]), (None, "Claude"))[1]
j.S["pending"] = None
check("play Blinding Lights by The Weeknd", call="job", source="Claude")
check("play the song Yellow", call="job", source="Claude")
check("play", "Playing", "to play")
for said, want in {"played dead fresh by Lil Baby on Spotify": "dead fresh by Lil Baby", "can you play some jazz": "jazz", "I want to listen to Drake": "Drake",
                   "open Spotify and play Drake": "Drake", "play Yellow by Coldplay please": "Yellow by Coldplay", "put on some chill music": "chill music"}.items():
    check(said, call="job", source="Claude"); assert x.song(re.sub("^can you ", "", said)) == want, (said, x.song(said))
for said in ("search Spotify for Drake", "find Drake on Spotify", "search for Drake on Spotify"):
    check(said, call="job", source="Claude"); assert len(calls) == 1  # nothing opens in front; assert x.music_search(said) == "Drake"
check("search for jazz history", call="google.com")
j.choices[:] = [{"uri": "a"}, {"uri": "b"}]
check("play the second one", call="job", source="Claude"); check("open Spotify", "Opening Spotify")
j.choices.clear()
assert x.song("hear me out") is None
check("add dentist Friday at 3pm", call="job", source="Claude")
check("Ad dentist on Friday at 3 p.m.", call="job", source="Claude"); assert calls[0][1].startswith("add dentist")
check("remind me to call mom tomorrow", call="job", source="Claude")
check("delete my meeting on Tuesday", call="job", source="Claude")
check("move my dentist to Monday", "not move them")
assert not x.is_add("make a list of good interview questions") and not x.is_add("create a haiku")
assert x.song("Play some Drake on Spotify") == "Drake" and x.song("play devil's advocate") is None

ok, line = x.check_new({"title": "Dentist", "start": "2026-12-25T15:00:00", "end": "2026-12-25T16:00:00"}, now)
assert line == "Add Dentist, tomorrow, 3 PM to 4 PM?" and ok == {"summary": "Dentist", "startTime": "2026-12-25T15:00:00", "endTime": "2026-12-25T16:00:00", "timeZone": x.mac_zone()}, line
assert x.check_new({"title": "Gym", "start": "2026-12-20T15:00:00", "end": "2026-12-20T16:00:00"}, now)[0] is None
assert x.check_new({"title": "Gym", "start": "2026-12-28T15:00:00", "end": "2026-12-28T16:00:00", "repeats": True}, now)[0] is None

# A change needs a fresh yes, straight after the question
def pend(age=0): j.S["pending"] = {"text": "?", "at": __import__("time").time() - age, "tool": "t", "input": {}, "event": None}
j.offer = None
pend(); check("yes", call="job", source="Claude"); assert j.S["pending"] is None
pend(); check("no", "left your calendar alone")
pend(); check("what time is it"); assert j.S["pending"] is None
j.ask = lambda q: calls.append(["ask", q])
pend(200); check("yes", call="ask", source="Claude")

# The guard allows only the exact change, once
def guard(tool, args, path):
    r = subprocess.run([sys.executable, "-I", "guard.py", path], input=json.dumps({"tool_name": tool, "tool_input": args}), capture_output=True, text=True)
    return json.loads(r.stdout)["hookSpecificOutput"]["permissionDecision"]
with tempfile.TemporaryDirectory() as d:
    def ticket():
        open(d + "/t", "w").write(json.dumps({"tool": "del", "input": {"eventId": "a"}})); return d + "/t"
    assert guard("del", {"eventId": "a"}, ticket()) == "allow"
    assert guard("del", {"eventId": "a"}, d + "/t") == "deny"
    assert guard("del", {"eventId": "b"}, ticket()) == "deny"
    assert guard("del", {"eventId": "a", "extra": 1}, ticket()) == "deny"
    assert guard("add", {"eventId": "a"}, ticket()) == "deny"

# Direct Spotify, against a pretend Spotify
import pathlib
from urllib.parse import parse_qs, urlsplit
import spotify_api as sa

T = lambda name, by, i: {"uri": f"spotify:track:{i}", "name": name, "artists": [{"name": by}]}
with tempfile.TemporaryDirectory() as d:
    w, sent = sa.Spotify(pathlib.Path(d) / "s.json"), []
    def fake(req):
        sent.append(req)
        if "api/token" in req.full_url:
            return {"access_token": "A", "refresh_token": "R", "expires_in": 3600}
        q = parse_qs(urlsplit(req.full_url).query)
        if "/search" in req.full_url:
            return {"tracks": {"items": [None, T("Yellow", "Coldplay", 1), T("Yellow", "Coldplay", 2), T("Other", "Someone", 3)]},
                    "artists": {"items": [{"uri": "spotify:artist:9", "name": "Drake"}]}, "playlists": {"items": [None, {"uri": "spotify:playlist:7", "name": "Chill"}]}}
        if "/me/playlists" in req.full_url:
            return {"items": [{"uri": "spotify:playlist:5", "name": "Gym Mix"}], "next": None}
        return {}
    w._send = fake
    for bad in ("nope", "https://evil.test"):
        try: w.start(bad); assert False
        except sa.SpotifyError: pass
    q = parse_qs(urlsplit(w.start("a" * 32)).query)
    assert q["redirect_uri"] == [sa.REDIRECT] and q["code_challenge_method"] == ["S256"]
    try: w.finish("code", "wrong"); assert False
    except sa.SpotifyError: assert not w.connected
    state = parse_qs(urlsplit(w.start("a" * 32)).query)["state"][0]
    w.finish("code", state)
    assert w.connected and (pathlib.Path(d) / "s.json").stat().st_mode & 0o77 == 0
    assert [h["uri"] for h in w.find("yelow by cold play", 3)] == ["spotify:track:1"]
    assert w.find("Bohemian Rhapsody by Queen") == []
    assert w.find("drake")[0]["uri"] == "spotify:artist:9" and w.find("chill music")[0]["uri"] == "spotify:playlist:7"
    assert w.playlist("gym mix")["uri"] == "spotify:playlist:5" and w.playlist("zzz") is None
    w.queue("spotify:track:1"); assert sent[-1].get_method() == "POST" and "uri=spotify%3Atrack%3A1" in sent[-1].full_url
# Music starts only after the announcement, and not at all if it is interrupted
order = []
real = j.say, j.start_uri
def fake_say(text, stop=False):
    j.turn += 1; j.talking = mine = j.turn; order.append(text)
    def end():
        order.append("done talking"); j.talking = 0
        if stop: j.turn += 1
    __import__("threading").Timer(0.2, end).start(); return mine
j.start_uri = lambda h: order.append("music") or "Playing Yellow by Coldplay."
hit = {"uri": "spotify:track:1", "name": "Yellow", "by": "Coldplay"}
j.say = fake_say
assert isinstance(j.play_uri(hit), j.Quiet) and order == ["Playing Yellow by Coldplay.", "done talking", "music"], order
order.clear(); j.say = lambda t: fake_say(t, True)
j.play_uri(hit); assert "music" not in order
j.say, j.start_uri = real
assert isinstance(j.command("next song")[0], j.Quiet)
check("Q1 Dance by Drake", call="job", source="Claude")
check("open chat", "Opening ChatGPT")
assert "ChatGPT" in j.hints() and j.transcribe(b"\0" * 32000) == ""
check("queue Yellow by Coldplay", call="job", source="Claude")
check("add Yellow by Coldplay to my queue", call="job", source="Claude")
# The song's vibe: only known genres and sensible numbers get through, and only for a song that keeps playing.
v = j.read_vibe('{"genre": "rnb", "energy": 3, "mood": -1, "bpm": 900, "vibe": "Smoky, <b>late-night", "sure": true}')
assert v == {"genre": "rnb", "energy": 1.0, "mood": 0.0, "bpm": 200, "vibe": "smoky, blate-night"}, v
assert j.read_vibe('{"genre": "polka", "energy": 0.5, "mood": 0.5, "bpm": 90, "vibe": "x", "sure": true}')["genre"] == "other"
v = j.read_vibe('{"genre": "indie", "energy": 0.5, "mood": 0.5, "bpm": 90, "vibe": "dreamy", "sure": false}')
assert v["genre"] == "other" and v["vibe"] == ""
import time, types
asked, keep = [], (j.run, j.spotify, j.find_vibe, j.S["music"])
j.run = lambda *a, **k: types.SimpleNamespace(returncode=0, stdout="", stderr="")
j.find_vibe = lambda t, a: asked.append(t)
song = lambda state, name, art="https://i.scdn.co/image/x": setattr(j, "spotify", lambda *a, **k: types.SimpleNamespace(stdout=f"{state}\n{name}\nSomeone\n{art}\n", stderr=""))
j.S["music"] = None
j.music = real_music; song("playing", "Test One"); j.music(); assert not asked  # may be skipped past
j.music(); j.music(); time.sleep(0.1); assert asked == ["Test One"], asked  # asked once
song("paused", "Test Two", "http://evil.test/x"); j.music(); j.music(); time.sleep(0.1)
assert asked == ["Test One"] and j.S["music"]["art"] == ""
j.run, j.spotify, j.find_vibe, j.S["music"] = keep

# News: stubbed stories, so nothing is fetched or opened.
import news
feed = b"<rss><channel><item><title>One &amp;amp; only</title><link>https://www.nytimes.com/a</link><description>&lt;p&gt;About one&lt;/p&gt;</description></item><item><title>Bad</title><link>https://evil.test/x</link></item><item><title>Two</title><link>https://www.nytimes.com/b</link></item></channel></rss>"
items = news.parse(feed)
assert [i["title"] for i in items] == ["One & only", "Two"] and items[0]["about"] == "About one", items
try:
    news.parse(b"<!DOCTYPE x [<!ENTITY a 'b'>]><rss/>"); assert False
except ValueError:
    pass
for said, want in (("what's the news", ("section", "top")), ("any tech news", ("section", "tech")), ("sports news", ("section", "sports")),
                   ("news about taiwan", ("topic", "taiwan")), ("any new email", None), ("open the news app", None), ("what's new", None)):
    assert news.asked(said) == want, said
for section in news.SECTIONS: news.cache[section] = (time.time(), items)
j.choices.clear(); j.offer = None
assert "One: One & only. Two: Two." in j.tell_news("section", "top")
check("tell me more about story one", "About one")
check("open story two", "Opening it", "https://www.nytimes.com/b")
check("open story five", "only have 2")
check("any tech news", call="job", source="Claude")
# Gym, and correcting a calendar request that was just made.
import actions as a
assert a.gym("add Jim at 11 AM") == "add gym at 11 AM" and a.gym("add lunch with Jim at 1") == "add lunch with Jim at 1"
assert all(map(a.correction, ("no i mean the gym", "i mean the other gym", "make it noon", "actually friday"))) and not any(map(a.correction, ("no", "no thanks", "what's next", "next song")))
check("add Jim at 11 AM tomorrow", call="job", source="Claude"); assert j.asked_for[0] == "add gym at 11 AM tomorrow"
check("I mean the other gym", call="job", source="Claude"); assert "Correction: I mean the other gym" in j.asked_for[0]
check("what time is it"); assert j.asked_for is None
# A new event shows at once, and a check that began before the change can't undo it.
import pathlib, tempfile
j.DATA = pathlib.Path(tempfile.mkdtemp())
j.S.update(events=[], syncing=False); tool = j.GCAL + "create_event"
j.claude_tools = lambda *a, **k: ("done", [(tool, {}, "{}", False)])
j.carry_out({"tool": tool, "input": {"summary": "Gym", "startTime": "2026-12-26T11:00:00", "endTime": "2026-12-26T12:00:00"}, "event": None})
assert [e["title"] for e in j.S["events"]] == ["Gym"] and j.S["synced"] == 0
reads = []
def slow_read():
    reads.append(1)
    if len(reads) == 1: j.changed = time.time() + 1
    return [{"title": f"copy {len(reads)}", "start": "2026-12-26T11:00:00"}]
j.read_calendar, j.read_inbox, j.mail_at = slow_read, lambda: 1 / 0, time.time()
real_sync(); assert j.S["events"][0]["title"] == "copy 2" and not j.S["sync_error"], (j.S["events"], j.S["sync_error"])
# The event panel: drafts, guests, voice edits, and nothing added without a yes or a click.
j.contacts.clear(); j.contacts.update({"maya@x.com": "Maya Lee", "sam.a@x.com": "Sam Ash", "sam.b@x.com": "Sam Bell"})
assert a.match_people("Maya", j.contacts) == [("maya@x.com", "Maya Lee")] and len(a.match_people("sam", j.contacts)) == 2 and a.match_people("Zed", j.contacts) == []
assert a.match_people("maia", j.contacts) == [("maya@x.com", "Maya Lee")] and a.match_people("New@Y.org", {}) == [("new@y.org", "")]
found = a.people([({}, {"events": [{"attendees": [{"email": "Me@x.com", "self": True}, {"email": "Bo@x.com", "displayName": "Bo"}, {"email": "c_1@resource.calendar.google.com"}, {"email": "bad"}]}]})])
assert found == {"bo@x.com": "Bo"}, found
for said in ("invite maya", "make it noon", "move it to sunday", "remove sam from the guest list", "add maya as a guest", "call it leg day", "extend it by 30 minutes", "start at 10"): assert a.is_edit(said), said
for said in ("yes", "no", "open slack", "add gym tomorrow at 5", "play yellow by coldplay", "pause the music", "what's the weather", "call mom", "make a playlist"): assert not a.is_edit(said), said
day = (datetime.now() + timedelta(days=2)).strftime("%Y-%m-%d")
heard = {"title": "Gym", "start": f"{day}T11:00:00", "end": f"{day}T12:00:00", "allDay": False, "invite": ["Maya"], "ask": ""}
j.understand = lambda job, text: dict(heard)
j.S.update(pending=None, job=None)
line = j.plan_add("x"); assert "email an invite to Maya Lee?" in line, line
assert j.draft()["guests"] == [{"email": "maya@x.com", "name": "Maya Lee"}] and j.S["pending"]["input"]["attendees"] == [{"email": "maya@x.com", "displayName": "Maya Lee"}]
heard = {"title": "Gym", "start": f"{day}T12:00:00", "end": f"{day}T13:00:00", "allDay": False, "invite": ["Zed", "Sam"], "remove": ["Maya"], "ask": ""}
line = j.edit_draft(j.S["pending"], "make it noon")
assert "don't have an email address for Zed" in line and "more than one Sam" in line and "12 PM to 1 PM" in line and j.draft()["guests"] == [] and j.draft()["guest"] == "Zed", line
rev = j.draft()["rev"]
base = {"title": "Leg day", "start": f"{day}T15:00:00", "end": f"{day}T16:30:00", "allDay": False, "guests": [{"email": "New@Y.org", "name": ""}]}
code, r = j.panel({**base, "action": "update"}); assert code == 200 and r["rev"] > rev and "Leg day" in r["text"] and "new@y.org" in r["text"], r
assert j.panel({**base, "action": "update", "guests": [{"email": "nope"}]})[0] == 400
assert j.panel({**base, "action": "update", "start": "2020-01-01T10:00:00", "end": "2020-01-01T11:00:00"})[0] == 400 and j.draft()["title"] == "Leg day"
check("what time is it"); assert j.draft(), "other commands keep the event on screen"
j.S["pending"]["at"] -= 200; r, _ = j.command("yes"); assert "Add Leg day" in r and j.draft()  # asks again after a while
sent = []; j.background, keep_bg = (lambda q, work: (sent.append(q), (None, "Claude"))[1]), j.background
assert j.panel({**base, "action": "add"})[0] == 200 and sent == ["add Leg day"] and j.S["pending"] is None
j.hold(tool, {"summary": "Next", "startTime": f"{day}T11:00:00", "endTime": f"{day}T12:00:00"}, "Add Next?"); shut = j.panel({"action": "cancel"})[1]["rev"]
j.hold(tool, {"summary": "Next", "startTime": f"{day}T11:00:00", "endTime": f"{day}T12:00:00"}, "Add Next?"); assert j.draft()["rev"] > shut; j.S["pending"] = None  # the page must not take this for the closed one
assert j.panel({**base, "action": "add"})[0] == 409 and len(sent) == 1  # a second click can't add it twice
j.hold(tool, {"summary": "Gym", "startTime": f"{day}T11:00:00", "endTime": f"{day}T12:00:00"}, "Add Gym?")
check("no", "left your calendar alone"); assert not j.draft()
j.claude_tools = lambda *a, **k: ("done", [(tool, {}, "refused", True)])
assert "wasn't changed" in j.carry_out({"tool": tool, "input": {"summary": "Gym", "startTime": f"{day}T11:00:00", "endTime": f"{day}T12:00:00"}, "event": None, "text": "Add Gym?"}) and j.draft()["title"] == "Gym"
j.background = keep_bg; j.S["pending"] = None

# Interview processes, with made-up companies
import track as tr
j.processes[:] = ps = [{"name": "Acme", "domain": "acme.io", "stage": "waiting to hear about round two", "waiting_on": "them", "last": "2026-12-10T10:00:00Z"},
                       {"name": "Globex", "stage": "This one is settled", "outcome": "closed"}, {"name": "Initech", "stage": "pick a time", "waiting_on": "me", "todo": "book the onsite"}]
at = datetime(2026, 12, 20, 12)
for said, want in (("any update from acme", ps[0]), ("have i heard back from acme", ps[0]), ("what's my status with globex", ps[1]), ("where do my interviews stand", "all"), ("how are my applications going", "all"),
                   ("add interview with acme tomorrow at 5", None), ("open acme", None), ("practice interview", None), ("what's the news", None), ("tech news", None), ("any new email", None), ("what's next", None)):
    assert tr.asked(said, ps) == want, said
whole = tr.report(ps, at); assert whole.startswith("Initech") and "Globex" not in whole and "Quiet for 10 days" in whole and "book the onsite" in whole, whole
assert "one is settled" in tr.line(ps[1], at)
assert "from:acme.io" in tr.query(ps[0]) and 'subject:"Initech"' in tr.query(ps[2])
raw = {"threads": [{"messages": [{"id": "2", "date": "2026-12-15", "sender": "me@x.edu", "labelIds": ["SENT"], "subject": "Re: hi", "snippet": "thanks"}, {"id": "1", "date": "2026-12-14", "sender": "hr@acme.io", "subject": "hi", "snippet": "hello"},
                                 {"id": "3", "date": "2026-12-16", "sender": "a@b.c", "subject": "Portal Access Code", "snippet": "924"}]}]}
assert [(m["id"], m["from"]) for m in tr.messages(raw, "")] == [("1", "hr@acme.io"), ("2", "me")]  # codes never go further
assert tr.check({"stage": "see https://evil.com now", "waiting_on": "send money", "next_date": "soon", "outcome": "hired"}) == {"stage": "see now", "todo": "", "next_date": "", "last_contact": "", "waiting_on": "nobody", "outcome": "open"}
assert tr.quiet_days({**ps[0], "last_contact": "2026-12-18"}, at) == 2 and tr.quiet_days(ps[0], at) == 10
hush_it = lambda t: tr.private(t, ps)
text, _ = b.rundown([{"title": "Acme phone screen", "start": "2026-12-21T10:00:00", "end": "2026-12-21T11:00:00", "allDay": False}], [{"from": "Kim at Acme", "subject": "Next steps"}], "", at, hush_it)
assert "Acme" not in text and "an interview" in text and "one unread email." in text, text
calls = []
j.claude_tools = lambda prompt, allowed, *a, **k: (calls.append(allowed), ("done", [(j.GMAIL + "search_threads", {"query": tr.query(p)}, json.dumps(raw), False) for p in ps]))[1]
j.claude = lambda prompt, *a, **k: (calls.append("read"), '{"stage":"All set","waiting_on":"them","outcome":"open"}')[1]
j.follow(); assert calls == [j.GMAIL + "search_threads"] + ["read"] * 3 and ps[1]["outcome"] == "closed" and not ps[0]["new"], calls
j.follow(); assert calls.count("read") == 3  # nothing new, so nothing is read again
raw["threads"][0]["messages"].append({"id": "4", "date": "2026-12-19", "sender": "hr@acme.io", "subject": "Good news", "snippet": "next round"})
j.follow(); assert ps[0]["new"]; j.followed = time.time(); j.tell_processes(ps[0]); assert not ps[0]["new"]
j.processes.clear()
# What Jarvis knows: dated, current, private
import about as ab, sqlite3, zipfile as zf
now = datetime(2027, 2, 1, 12)
F = lambda i, fact, source="gmail", date="2027-01-20", until="", area="trips": {"id": i, "area": area, "fact": fact, "source": source, "date": date, "until": until}
old = [F("a", "You fly to Paris on February 12."), F("b", "You have a midterm on January 25.", until="2027-01-25"), F("c", "You like techno.", date="2026-08-01"), F("d", "You live in Gracia.", "you", "2026-01-01")]
assert [f["id"] for f in ab.current(old, now)] == ["a", "d"]  # past and long unconfirmed facts go; the user's own stay
got = [{"id": "m1", "date": "2027-01-30", "text": "trip moved"}]
new = ab.merge(old, {"add": [{"area": "trips", "fact": "You fly to Paris on February 19.", "item": 0, "until": "2027-02-21"}, {"area": "x", "fact": "no source", "item": 9}, {"area": "x", "fact": "password: hunter2", "item": 0}], "drop": ["a", "d"]}, got, "gmail", now, lambda: "n")
assert [(f["id"], f["date"]) for f in new] == [("d", "2026-01-01"), ("n", "2027-01-30")], new
assert ab.merge(old, {"add": [{"fact": "You went to Rome.", "item": 0, "until": "2027-01-02", "area": "trips"}]}, got, "gmail", now, lambda: "n")[-1]["id"] != "n"
assert ab.usable([{"id": 1, "date": "2027-01-01", "text": "my api key is"}, {"id": 2, "date": "2027-01-01", "text": "Acme interview"}, {"id": 3, "date": "2027-01-01", "text": "study plan"}], lambda t: "Acme" in t)[0]["id"] == 3
assert ab.best(old, "that I fly to Paris")["id"] == "a" and ab.best(old, "something else") is None
with tempfile.TemporaryDirectory() as d:
    d = pathlib.Path(d); c1 = sqlite3.connect(d / "state_5.sqlite"); c2 = sqlite3.connect(d / "thread_history_1.sqlite")
    c1.execute("create table threads (id, title, updated_at)"); c1.execute("create table thread_spawn_edges (child_thread_id)"); c1.executemany("insert into threads values (?,?,?)", [("t", "RL project", 1800000000), ("sub", "helper", 1800000000)]); c1.execute("insert into thread_spawn_edges values ('sub')"); c1.commit()
    c2.execute("create table thread_items (thread_id, item_type, item_json, created_at_ms)"); c2.execute("insert into thread_items values ('t','userMessage',?,1)", (json.dumps({"content": [{"type": "text", "text": "help me train an agent"}]}),)); c2.commit()
    x = ab.codex_items(d, 0); assert len(x) == 1 and "train an agent" in x[0]["text"], x
    with zf.ZipFile(d / "e.zip", "w") as z:
        z.writestr("conversations.json", json.dumps([{"id": "1", "title": "Trip ideas", "update_time": 1800000000, "mapping": {"r": {"message": None}, "u": {"message": {"author": {"role": "user"}, "create_time": 1, "content": {"parts": ["plan Lisbon", {"image": 1}]}}}, "a": {"message": {"author": {"role": "assistant"}, "content": {"parts": ["sure"]}}}}}, {"id": "2", "title": "old", "update_time": 5, "mapping": {}}]))
    x = ab.chatgpt_items(d / "e.zip", 1000); assert len(x) == 1 and "plan Lisbon" in x[0]["text"] and "sure" not in x[0]["text"], x
j.facts.clear(); j.learned.update(at=0, seen=[])
check("remember that my landlord wants the deposit Friday", "remember"); assert j.facts[0]["source"] == "you" and "landlord" in j.facts[0]["fact"]
check("remember my password is hunter2", "don't keep"); assert len(j.facts) == 1
check("what do you know about my trips", "don't know anything"); check("forget the landlord deposit", "Forgotten"); assert not j.facts
j.calendar_names.update({"c1": "Club Exec Calendar", "c2": "Home"}); j.S["events"] = [{"title": "x", "calendar": "c1"}, {"title": "y", "calendar": "c2"}]
kept = {}; j.remember, keep_r = (lambda k, v: (kept.update({k: v}), j.CFG.update({k: v}))), j.remember
check("hide the club exec calendar", "Hiding Club Exec"); assert kept["hidden_calendars"] == ["c1"] or "c1" in kept["hidden_calendars"]; assert [e["title"] for e in j.S["events"]] == ["y"]
check("show the club exec calendar", "Showing"); assert "c1" not in kept["hidden_calendars"]; j.remember = keep_r
# Personal answers use no tools, and never reach a call that can search the web
seen_calls = []; j.S["events"] = []
def fake_claude(prompt, model, builtin, allowed, *a, **k):
    seen_calls.append((prompt, allowed)); return "Public answer" if allowed else ('{"answer":"","search":"good tapas in Rome"}' if "tapas" in prompt.split("User: ")[-1] else '{"answer":"Your secret trip is Friday.","search":""}')
j.claude = fake_claude; j.practice = None; j.history.clear()
real_ask("when is my trip"); assert seen_calls[-1][1] == "" and "secret trip" in j.S["reply"]["text"]
real_ask("who won the election"); assert seen_calls[-1][1] and "secret trip" not in seen_calls[-1][0]
real_ask("where should i get tapas"); assert seen_calls[-1][1] and "good tapas in Rome" in seen_calls[-1][0] and "secret trip" not in seen_calls[-1][0]
full = ab.mail_items({"threads": [{"id": "T", "messages": [{"id": "m", "date": "2027-01-02", "sender": "a@b.c", "subject": "Your booking is complete", "snippet": "hi", "plaintextBody": "Rome to Rome https://x.y/z 5 March"}]}]}, "trips")[0]
assert full["booking"] and "Rome" in full["text"] and "https" not in full["text"]
j.S.update(job=None, pending=None); check("does anything on my calendar clash with my trip", call="ask", source="Claude"); check("what do i have today", source="calendar")
assert ab.mail_items({"threads": [{"id": "T", "messages": [{"id": "m", "date": "2027-01-02", "sender": "me@x.edu", "subject": "Trip: Lisbon", "snippet": "Day 1"}]}]}, "trips")[0]["booking"]  # a plan the user emails themself is opened in full
for said in ("open Muse", "open muse.", "open Meta Muse", "open muse ai"):
    calls.clear(); check(said, "Opening Muse"); assert ["open", "https://muse.ai"] in calls, calls
calls.clear(); j.command("open Music"); assert ["open", "https://muse.ai"] not in calls
# Time zones: planning a stay from home, being there, and planning home from there
from unittest import mock
import actions as x
x.stays[:] = [{"city": "Rome", "from": "2027-01-05", "to": "2027-05-01", "zone": "Europe/Rome", "lat": 41.9, "lon": 12.5}]; x.home = "America/Los_Angeles"
ev = lambda d: {"title": "Dinner", "start": f"{d}T20:00:00", "end": f"{d}T21:00:00"}
LA, MAD = mock.patch.object(x, "mac_zone", lambda: "America/Los_Angeles"), mock.patch.object(x, "mac_zone", lambda: "Europe/Rome")
with LA:
    c, line = x.check_new(ev("2027-01-20"), datetime(2026, 12, 25)); assert c["timeZone"] == "Europe/Rome" and line.endswith("Rome time?"), (c, line)
    c, line = x.check_new(ev("2026-12-28"), datetime(2026, 12, 25)); assert c["timeZone"] == "America/Los_Angeles" and "time?" not in line
    c, _ = x.check_new({"title": "Trip", "start": "2027-01-20T00:00:00", "end": "2027-01-21T00:00:00", "allDay": True}, datetime(2026, 12, 25)); assert "timeZone" not in c
with MAD:
    c, line = x.check_new(ev("2027-01-20"), datetime(2027, 1, 15)); assert c["timeZone"] == "Europe/Rome" and "time?" not in line
    c, line = x.check_new(ev("2027-05-20"), datetime(2027, 4, 15)); assert c["timeZone"] == "America/Los_Angeles" and line.endswith("home time?")
with mock.patch.object(x, "mac_zone", lambda: "Europe/Dublin"):  # a weekend away during the stay
    assert x.check_new(ev("2027-03-13"), datetime(2027, 3, 12))[0]["timeZone"] == "Europe/Dublin"
with LA, mock.patch.object(x, "datetime", wraps=datetime) as fake:
    fake.now.return_value = datetime(2026, 12, 25)
    assert x.to_local("2027-01-20T08:00:00Z") == "2027-01-20T09:00:00"  # shown in Rome time
x.stays.clear()
# Weather units follow the country
import io
def forecast(tz):
    return lambda *a, **k: io.BytesIO(json.dumps({"timezone": tz, "current": {"temperature_2m": 10.0, "weather_code": 0, "cloud_cover": 0}, "daily": {"temperature_2m_max": [15.0], "temperature_2m_min": [5.0]}}).encode())
keep_w, keep_p = j.S["weather"], j.S["place"]; j.CFG["units"] = "auto"
with mock.patch.object(j.urllib.request, "urlopen", forecast("Europe/Rome")): j.weather(); assert (j.S["weather"]["temp"], j.S["weather"]["unit"]) == (10, "C")
with mock.patch.object(j.urllib.request, "urlopen", forecast("America/Los_Angeles")): j.weather(); assert (j.S["weather"]["temp"], j.S["weather"]["unit"], j.S["weather"]["high"]) == (50, "F", 59)
j.S["weather"], j.S["place"] = keep_w, keep_p
# Top three
import three as th
mk = lambda *a: [{"id": str(n), "text": v, "done": False, "by": "jarvis"} for n, v in enumerate(a)]
have = mk("Pack your carry-on", "Finish one word game puzzle", "Go to the gym")
for said, want in {"what's my top three": ("tell", None), "What should I do today": ("tell", None), "new top three": ("new", None), "give me a new top three": ("new", None), "I finished number two": ("done", 1), "done with the first one": ("done", 0), "mark number 3 done": ("done", 2),
                   "I did the gym": ("done", 2), "I finished the word game puzzle": ("done", 1), "undo number two": ("undo", 1), "change number two to call mom": ("set", 1), "add buy adapters to my top three": ("add", None)}.items():
    assert (th.asked(said, have) or (None, 0))[:2] == want, (said, th.asked(said, have))
for said in ("play number two", "the first one", "I finished my interview with Acme", "add gym tomorrow at 5", "change the time to 5", "pick three", "make one for friday", "what do i have today", "i'm done"):
    assert th.asked(said, have) is None, (said, th.asked(said, have))
keep_saved, j.keep_three = j.keep_three, lambda: None
prompts = []; j.claude = lambda p, *a, **k: prompts.append((p, a)) or '{"items":["Prepare for your talk with Acme","Pack your bag","Book a museum","Read a chapter"]}'
j.S["today"] = {"date": "2000-01-01", "items": mk("Old thing")}; j.processes[:] = [{"name": "Acme", "stage": "Acme screen done", "last": "2026-12-20T00:00:00Z"}, {"name": "Bigco", "outcome": "closed", "stage": "x"}]
j.facts.clear(); j.make_three(); got = [i["text"] for i in j.S["today"]["items"]]
assert "Acme" not in " ".join(got) and "Pack your bag" in got, got
assert "Acme" not in prompts[0][0] and "Bigco" not in prompts[0][0] and prompts[0][1][1:3] == ("", ""), prompts[0]
assert "Old thing (not done)" in prompts[0][0]; j.make_three(); assert len(prompts) == 1  # once a day
j.S.update(job=None, pending=None); check("done with number one", "left today"); assert j.S["today"]["items"][0]["done"]
check("add call mom to my top three", "call mom"); assert j.S["today"]["items"][-1]["by"] == "you" and len(j.S["today"]["items"]) == 3
j.make_three(True); assert j.S["today"]["items"][0]["done"] and any(i["text"] == "Call mom" for i in j.S["today"]["items"])
j.keep_three = keep_saved; j.processes.clear()
assert x.hide_code("Your StubHub One Time Pin: 185659") == "Your StubHub One Time Pin: ••••" and x.hide_code("482913 is your code") == "•••• is your code" and x.hide_code("Order 185659 shipped") == "Order 185659 shipped"
# Packing list
j.keep_bag = lambda: None; j.bag.clear(); j.S.update(job=None, pending=None)
check("add socks, a hat and sunscreen to my packing list", "Added 3 things"); check("remind me to pack my passport", "passport"); assert [i["text"] for i in j.bag] == ["Socks", "Hat", "Sunscreen", "Passport"], j.bag
check("I packed my passport", "Checked off Passport. 3 left"); check("what's left to pack", "1 of 4 done"); check("take the hat off my packing list", "Removed Hat"); check("I packed the kitchen sink", "not sure which")
check("add my password is hunter2 to my packing list", "don't keep"); before = j.go["at"]; check("show my packing list", "Still to go"); assert j.go["path"] == "/packing" and j.go["at"] > before
import packing as pk
for said in ("add gym tomorrow at 5", "open Muse", "what do i have today", "add call mom to my top three", "remind me to call mom tomorrow at 5"): assert pk.asked(said) is None, said
print("All checks passed")
