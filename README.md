# Jarvis

A voice assistant and live dashboard for macOS that I designed and built as a personal project. Hold a key, talk, and it answers aloud, changes your calendar, controls your music and keeps the day on one screen.

[![Jarvis turning a spoken request into a calendar draft](docs/images/preview.gif)](docs/jarvis-demo.mp4)

**[Watch the demo with sound (2:26)](docs/jarvis-demo.mp4)**

*The video and screenshots use demo mode: sample data and scripted model replies. The interface, command routing, approval gate and voice are the real ones.*

## Highlights

- **Speech stays on the Mac.** Whisper on MLX transcribes and Kokoro speaks. No audio is uploaded.
- **Fast path first.** Clear commands are matched in code and answered without a model. Only open questions go to Claude.
- **Every calendar change needs a yes.** A one-time ticket and a tool hook allow exactly the change you approved, once.
- **Private data is kept away from the web.** Calls that see mail, calendar or personal facts have no web tools. Calls with web tools aren't given that data.
- **A screen drawn in code.** The orb, sky, day dial and event panel are Canvas and CSS in one page, with no framework or image files.

## What it does

| | |
|---|---|
| ![Dashboard](docs/images/dashboard.jpg) **Dashboard.** Calendar, mail, news, music, git projects and system status, with a 24-hour dial of today's events. | ![Event draft](docs/images/event-draft.jpg) **Event drafts.** "Add gym tomorrow at 5" opens a draft. Change it by voice, keyboard or drag. |
| ![Night Drive](docs/images/music-night-drive.jpg) **Music.** Search, play, queue and skip on Spotify. Colors follow the song's genre, energy and cover. | ![Interviews](docs/images/interviews.jpg) **Interview tracking.** Reads where each process stands from email, read-only. |
| ![Memory](docs/images/memory.jpg) **Memory.** Short dated facts that expire. All of them can be seen, corrected and deleted. | ![Packing list](docs/images/packing-list.jpg) **Lists.** A packing list and a daily top three, by voice or by hand. |
| ![Rain](docs/images/sky-rain.jpg) **Live sky.** Sun position is calculated from the time and place. Cloud, rain, fog and snow follow the weather. | ![Night](docs/images/sky-night.jpg) **Any hour.** The same screen at night. |

It also gives a spoken briefing when you return after 30 minutes away, runs spoken practice interviews, handles stays in other time zones, reads the news aloud, opens apps and projects, and answers from any app while you hold Option-J.

## How it works

```mermaid
flowchart LR
    you([Voice or text]) --> stt[Whisper on MLX]
    stt --> router{Command router}
    router -->|clear command| mac[Mac, Spotify, saved data]
    router -->|calendar change| draft[Draft on screen] -->|yes| guard[One-time approval hook] --> gcal[(Google Calendar)]
    router -->|personal question| closed[Claude, no tools]
    router -->|general question| open[Claude, web search only]
    mac --> tts[Kokoro voice]
    closed --> tts
    open --> tts
```

| Layer | Built with |
|---|---|
| Server | Python 3.11 standard library HTTP server, threads for background work |
| Speech in | `mlx-whisper` (small.en), given app, project and artist names as hints |
| Speech out | `kokoro-onnx`, blended voices with pitch and room effects in NumPy |
| Reasoning | Claude Code in headless mode: Haiku for parsing, Sonnet for answers |
| Interface | One HTML file: Canvas 2D, Web Audio, plain JavaScript |
| Native apps | Swift: a full-screen WebKit window and a global push-to-talk key |

[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) covers the design, the security model and the known limits.

## Try the demo

Needs a Mac with Apple silicon and [uv](https://docs.astral.sh/uv/). No accounts or keys.

    uv run demo.py

Open http://localhost:4750 and type "add gym tomorrow at 5 pm", "invite Maya", then "yes". The demo is silent, has no speech recognition, opens nothing and saves nothing to your accounts.

## Run it for real

Also needs a signed-in [Claude Code](https://code.claude.com/docs) with the Google Calendar and Gmail connectors.

    uv sync
    cp config.example.json config.json
    mkdir -p .data/voice && cd .data/voice
    curl -LO https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx
    curl -LO https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin
    cd ../..
    ./Jarvis.command

`./install.sh` builds the Mac apps and starts Jarvis at login. `./install.sh remove` undoes that. For fast music search, open http://localhost:4747/spotify (needs Spotify Premium).

Set your city, projects folder, editor, hidden calendars and longer stays in `config.json`. Personal data is kept in `.data/`. Git ignores both.

## Tests

    uv run test_commands.py

The checks cover command routing, date and time zone handling, drafts, the approval gate, mail parsing and memory rules. System calls and model calls are replaced, so nothing is opened or changed.

## Status

A finished personal project by [Nikhil Rajgopal](https://github.com/nikhilrajgopal), not under active development.
