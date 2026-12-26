"""The packing list: what the user says about it. The list itself lives only in .data/packing.json."""
import re

MINE = r"(?:my |the )?packing list"


def split(text):
    """"socks, a hat and sunscreen" is three things; "mac and cheese" is one."""
    parts = re.split(r",\s*(?:and\s+)?|\s+and\s+", text) if "," in text else [text]
    return [re.sub(r"^(?:my|the|a|an|some)\s+", "", p.strip(" ."), flags=re.I)[:100] for p in parts if p.strip(" .")]


def find(text, items):
    """The one item meant, or None if it isn't clear."""
    want = set(re.findall(r"[a-z0-9]{3,}", text.lower())) - {"the", "and", "from", "all"}
    stem = lambda w: w.rstrip("s")
    score = sorted(((len({stem(w) for w in want} & {stem(w) for w in re.findall(r"[a-z0-9]{3,}", i["text"].lower())}) / max(1, len(want)), n) for n, i in enumerate(items)), reverse=True)
    if not score or score[0][0] < 0.6 or (len(score) > 1 and score[1][0] == score[0][0]):
        return None
    return items[score[0][1]]


def asked(t):
    """(action, text) or None if this isn't about packing."""
    low = t.lower().replace("’", "'")
    if re.fullmatch(rf"(?:show(?: me)?|open|see|what's on|what is on|read)?\s*{MINE}", low):
        return "show", ""
    if re.fullmatch(r"what(?:'s| is)? left to pack|what (?:else )?(?:do|should) i (?:still |else )?(?:need to |have to )?pack|what have(?:n't i| i not) packed(?: yet)?|how(?:'s| is) (?:my |the )?packing(?: going)?", low):
        return "left", ""
    if m := re.fullmatch(rf"(?:add|put) (.+?) (?:to|on|in) {MINE}", t, re.I) or re.fullmatch(r"(?:remind me to|i (?:still )?(?:need|have) to|don't let me forget to) pack (.+)", t, re.I):
        return "add", m[1]
    if m := re.fullmatch(rf"(?:remove|delete|take) (.+?) (?:from|off|off of) {MINE}", t, re.I):
        return "remove", m[1]
    if m := re.fullmatch(r"(?:i've |i have |i )?(?:just |already )?packed (.+)", t, re.I) or re.fullmatch(r"(.+?) (?:is|are) packed", t, re.I):
        return "done", m[1]
    return None


def spoken(items):
    left = [i["text"] for i in items if not i["done"]]
    if not items:
        return "Your packing list is empty. Say, add something to my packing list."
    if not left:
        return "Everything on your packing list is done."
    return f"{len(items) - len(left)} of {len(items)} done. Still to go: " + ", ".join(left[:4]) + (f", and {len(left) - 4} more." if len(left) > 4 else ".")
