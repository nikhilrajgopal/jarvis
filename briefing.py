"""When to give the welcome-back briefing, and what it says. No side effects, so it is easy to test."""
import re
from datetime import datetime, timedelta

AWAY = 30 * 60        # gone this long before a return counts
COOLDOWN = 3 * 3600   # at most one automatic briefing in this time
INTERVIEW = re.compile(r"\b(interview|phone screen|technical screen|onsite|superday|assessment)\b", re.I)


class Presence:
    """Notices the user coming back: input after a long gap, with the screen unlocked. Sleep counts as a gap."""

    def __init__(self, now):
        self.last = now

    def returned(self, now, idle, locked):
        if idle > 10:
            return False
        if now - self.last > AWAY:
            if locked():
                return False  # still at the login screen
            self.last = now
            return True
        self.last = now
        return False


def busy(events, now):
    return any(not e["allDay"] and datetime.fromisoformat(e["start"]) <= now < datetime.fromisoformat(e["end"]) for e in events)


def spoken_time(iso, now):
    d = datetime.fromisoformat(iso)
    days = (d.date() - now.date()).days
    t = d.strftime("%-I:%M %p").replace(":00", "")
    return f"today at {t}" if days == 0 else f"tomorrow at {t}" if days == 1 else f"{d.strftime('%A')} at {t}"


def opening(name, weather, now):
    hello = "Good morning" if 5 <= now.hour < 11 else "Welcome back"
    text = f"{hello}, {name}." if name else f"{hello}."
    if weather:
        text += f" It's {weather['temp']} and {weather['text']} in {weather['city']}."
    return text


def rundown(events, mail, error, now, private=lambda text: False):
    """Return (text, interview event or None). Anything private is mentioned aloud without its name."""
    said = lambda e: ("an interview" if INTERVIEW.search(e["title"]) else "a private event") if private(e["title"]) else e["title"]
    if error:
        return "I couldn't check your calendar and mail just now.", None
    if mail:
        who = list(dict.fromkeys(m["from"] for m in mail if not private(m["from"] + " " + m.get("subject", ""))))[:2]
        out = [(f"You have {len(mail)} unread emails" + (f", including {' and '.join(who)}." if who else "."))
               if len(mail) > 1 else "You have one unread email" + (f", from {who[0]}." if who else ".")]
    else:
        out = ["No unread mail."]
    ahead = [e for e in events if not e["allDay"] and datetime.fromisoformat(e["start"]) > now]
    today = [e for e in ahead if e["start"][:10] == now.date().isoformat()]
    if len(today) > 1:
        out.append(f"{len(today)} things left today. First, {said(today[0])}, {spoken_time(today[0]['start'], now)}.")
    elif ahead:
        out.append(f"{'Next' if today else 'Nothing else today. Next'} is {said(ahead[0])}, {spoken_time(ahead[0]['start'], now)}.")
    else:
        out.append("Your calendar is clear this week.")
    talk = next((e for e in ahead if INTERVIEW.search(e["title"]) and
                 datetime.fromisoformat(e["start"]) - now < timedelta(days=7)), None)
    if talk and talk is not ahead[0]:
        out.append(f"Your {'interview' if private(talk['title']) else talk['title']} is {spoken_time(talk['start'], now)}.")
    return " ".join(out), talk
