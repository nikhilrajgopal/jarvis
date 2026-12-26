# Architecture

Jarvis is one local Python process, one web page and two small Swift apps. The page asks `/api/state` for the full state once a second and draws it. All actions are POST requests to the same server.

## Files

| File | Role |
|---|---|
| `server.py` | HTTP server, command router, Claude calls, background readers, speech |
| `actions.py` | Calendar requests: prompts, validation, time zones, spoken dates |
| `guard.py` | Hook that approves or refuses a calendar change |
| `about.py`, `three.py`, `track.py`, `packing.py` | Memory, daily top three, interview tracking, packing list |
| `briefing.py`, `news.py`, `voice.py`, `spotify_api.py` | Briefings, New York Times feeds, voice effects, Spotify Web API sign-in and playback |
| `index.html`, `about.html`, `packing.html`, `spotify.html` | The interface |
| `window.swift`, `talk.swift`, `place.swift` | Full-screen window, Option-J push-to-talk, city lookup |
| `demo.py` | The same server with sample data |

## A request, step by step

1. The page records 16 kHz audio while Space is held and posts it to `/api/listen`. The microphone buffer keeps the moment before the key press, so the first word isn't cut off.
2. Whisper transcribes it on one dedicated thread, because MLX has to stay on one thread.
3. `command()` tries the clear cases in order: answers to an open draft, music, lists, memory, news, apps, calendar. Order matters, since "add milk to my packing list" and "add gym at 5" start the same way.
4. A match is answered at once. Slower work runs in the background and shows up in the next state update.
5. Anything else goes to Claude.
6. The reply is split into sentences. Kokoro makes the next one while the current one plays, so speech starts sooner. New input stops it.

## Changing the calendar safely

A model turns speech into a calendar event, so a mistake or a hostile event title must not be able to change anything on its own.

1. Claude Haiku turns the words into JSON. It has no tools.
2. `actions.check_new` validates the dates, length and guests, and builds the exact tool input.
3. The draft is shown and read back. It can be edited, and each edit is validated again.
4. On yes, the exact tool name and input are written to a ticket file.
5. A separate Claude call is asked to make that one tool call. No calendar write tool is allowed by default.
6. `guard.py` runs as a `PreToolUse` hook. It renames the ticket, so it works only once, and compares the call with it. Any difference is refused. If the hook fails, the change is refused too.

## Keeping private data away from the web

| Call | Sees | Tools |
|---|---|---|
| Calendar and mail readers | Google data | Read-only connector tools |
| Parsing and memory | Requests, mail text | None |
| Personal questions | Facts, calendar, interviews | None |
| General questions | The question, the city, earlier general questions | Web search and fetch |

If a personal question needs the web, the closed call writes one general question with the private details left out, and only that is passed on. This rests on the prompt, so it lowers the risk but doesn't remove it.

Tool results are read from the tool output itself, not from the model's retelling of it, so event times and senders can't be misquoted.

The server listens on 127.0.0.1 only. API requests need an exact `Host` header and a random token that only its own pages hold, which blocks other websites and DNS rebinding.

## Memory that stays current

Facts are single sentences with a date, a source and an optional end date. Finished facts are dropped. Facts from email or other apps disappear after 120 days unless something confirms them. Only the user can replace something they said themselves. Text that looks like a password or code is never stored.

## The interface

- The orb is 3,400 points on a Fibonacci sphere, projected in 2D and displaced by sine waves and the microphone level.
- The sky uses the sun's height, calculated from date, time and position. Color stops are blended between night, twilight and day.
- Song colors start from a genre hue, then shift towards the album cover's strongest color.
- Columns drop their least important lines when space runs out, so text doesn't overlap.
- Animation stops when the system asks for reduced motion.

## Known limits

- It works only while the Mac is on.
- Calendar and mail reads go through a headless Claude session, which is slower than calling Google's API directly.
- It can add and delete events, but not edit existing ones.
- The router is a hand-ordered list of patterns. Adding commands means checking for overlap, which is what most of the tests are for.
- `server.py` is about 1,700 lines and would be the first thing to split up.
- There is no measured benchmark for recognition accuracy or response time.
