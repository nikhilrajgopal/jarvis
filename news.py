"""New York Times headlines from its public feeds. No account or key, and nothing about the user is sent."""
import html, re, ssl, time, urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

import certifi

FEED = "https://rss.nytimes.com/services/xml/rss/nyt/{}.xml"
SECTIONS = {"top": "HomePage", "world": "World", "us": "US", "politics": "Politics", "business": "Business", "tech": "Technology",
            "science": "Science", "health": "Health", "arts": "Arts", "sports": "https://www.nytimes.com/athletic/rss/news/"}
WORDS = {"technology": "tech", "international": "world", "global": "world", "national": "us", "american": "us", "u.s": "us", "u.s.": "us", "political": "politics",
         "sport": "sports", "medical": "health", "culture": "arts", "art": "arts", "economy": "business", "money": "business", "finance": "business",
         "main": "top", "latest": "top", "breaking": "top", "today's": "top", "headline": "top", "other": "top", "more": "top"}
FRESH = 600
cache = {}
NTH = {w: i % 5 for i, w in enumerate("first second third fourth fifth one two three four five 1 2 3 4 5".split())}


def parse(raw):
    if b"<!ENTITY" in raw or b"<!DOCTYPE" in raw:
        raise ValueError("unexpected feed")
    clean = lambda s: " ".join(html.unescape(re.sub(r"<[^>]+>", " ", s or "")).split())
    out = []
    for i in ET.fromstring(raw).iter("item"):
        title, link = clean(i.findtext("title")), (i.findtext("link") or "").strip()
        if title and link.startswith("https://www.nytimes.com/"):
            out.append({"title": title[:200], "link": link, "about": clean(i.findtext("description"))[:400]})
    return out


def get(section="top"):
    """Stories in one section, at most ten minutes old. Keeps the last good copy if the Times can't be reached."""
    at, items = cache.get(section, (0, []))
    if time.time() - at < FRESH:
        return items
    f = SECTIONS[section]
    try:
        with urllib.request.urlopen(f if f.startswith("http") else FEED.format(f), timeout=8,
                                    context=ssl.create_default_context(cafile=certifi.where())) as r:
            items = parse(r.read(3_000_000)) or items
        cache[section] = (time.time(), items)
    except (OSError, ValueError, ET.ParseError):
        if not items:
            raise
    return items


def find(topic):
    """Stories that mention every word of the topic, across all sections."""
    def quiet(s):
        try:
            return get(s)
        except (OSError, ValueError, ET.ParseError):
            return []
    with ThreadPoolExecutor(5) as pool:
        lists = list(pool.map(quiet, SECTIONS))
    words = [w for w in re.findall(r"[\w']+", topic.lower()) if w not in ("the", "a", "an", "of", "in", "and", "on")]
    hits = {}
    for i in (i for items in lists for i in items):
        text = f"{i['title']} {i['about']}".lower()
        if words and all(re.search(rf"\b{re.escape(w)}", text) for w in words):
            hits.setdefault(i["link"], i)
    return sorted(hits.values(), key=lambda i: not all(w in i["title"].lower() for w in words))


def asked(low):
    """("section", name), ("topic", words) or None for something that isn't about the news."""
    low = re.sub(r"\s+(?:today|right now|this morning|tonight|please)$", "", low)
    low = re.sub(r"^any(?=tech\b)", "any ", low)  # often heard as one word
    m = re.fullmatch(r"(?:(?:what's|what is|what are|whats|give me|tell me|read|read me|show me|get me|check|any|is there any|catch me up on|do you have)\s+)*"
                     r"(?:about\s+)?(?:(?:the|any|some|me|happening|going on|in)\s+)*(?:(?:new york times|nyt|times)\s+)?(?:(?P<a>[\w.' ]+?)\s+)?"
                     r"(?:news|headlines|top stories|top story)(?:\s+(?:from|in|on)\s+(?:the\s+)?(?:new york times|nyt|times))?"
                     r"(?:\s+(?:about|on|in|from|for|regarding)\s+(?P<b>.+?)(?:\s+(?:from|in|on)\s+(?:the\s+)?(?:new york times|nyt|times))?)?", low)
    if not m:
        if re.fullmatch(r"(?:what's|what is|what does) (?:in |on )?(?:the )?(?:new york times|nyt)(?: say(?:ing)?)?|(?:what's|what is) (?:happening|going on) in the world|current events", low):
            return "section", "world" if "world" in low else "top"
        return None
    words = re.sub(r"^(?:the|a|any|some|latest|new|recent|today's|new york times|nyt|top|breaking)\s+", "", m["b"] or m["a"] or "top").strip()
    words = WORDS.get(words, words)
    if words in ("new york times", "nyt", "the", "new", "any", "some", "the times", "the world"):
        words = "world" if "world" in words else "top"
    return ("section", words) if words in SECTIONS else ("topic", words)


def nth(low, loose):
    """(index, "open" or "more") for "open the second story" or "tell me more about story two"."""
    n = "|".join(NTH)
    kind = r"(?:story|article|headline|one|number)"
    m = re.fullmatch(rf"(open|read|show me|pull up|tell me(?: more)?(?: about)?|more about|more on)\s+(?:the\s+)?(?:{kind}\s+)?({n})(?:\s+{kind})?", low)
    if m and (loose or re.search(r"\b(story|article|headline)\b", low)):
        return NTH[m[2]], "open" if m[1] in ("open", "show me", "pull up") else "more"
    if loose and low in ("tell me more", "more about that", "tell me more about that", "tell me more about it"):
        return 0, "more"
    if loose and low in ("open it", "open that", "open that story", "open the story", "open the article"):
        return 0, "open"
    return None


def spoken(items, name):
    head = {"top": "Top stories in the New York Times"}.get(name, f"From the New York Times on {name}" if name not in SECTIONS else
                                                          {"us": "U.S.", "tech": "Technology"}.get(name, name.capitalize()) + " news in the New York Times")
    parts = [f"{w}: {i['title'].rstrip('.')}" for w, i in zip(("One", "Two", "Three"), items)]
    return f"{head}. {'. '.join(parts)}."
