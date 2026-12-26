"""Direct Spotify Web API access, signed in with PKCE (no client secret)."""
import base64, difflib, hashlib, json, re, secrets, ssl, subprocess, threading, time, urllib.error, urllib.request
from urllib.parse import urlencode

import certifi

REDIRECT = "http://127.0.0.1:4747/callback"
SCOPES = "user-modify-playback-state user-read-playback-state user-library-read playlist-read-private"
MOOD = re.compile(r"\b(music|vibes?|mood|playlist|beats|mix|hits|jazz|lo-?fi|chill|study|focus|workout|party|sleep|relaxing|classical|country|rap|rock|house|r&b)\b", re.I)


class SpotifyError(Exception):
    pass


def close(a, b):
    a, b = (re.sub(r"\(.*?\)| - .*|[^a-z0-9 ]", "", s.lower()).strip() for s in (a, b))
    return 1.0 if a and a == b else difflib.SequenceMatcher(None, a, b).ratio()


class Spotify:
    def __init__(self, path):
        self.path, self.lock, self.login = path, threading.Lock(), None
        try:
            self.auth = json.loads(path.read_text())
        except (OSError, ValueError):
            self.auth = {}

    @property
    def connected(self):
        return bool(self.auth.get("refresh_token"))

    def _send(self, req):
        ctx = ssl.create_default_context(cafile=certifi.where())
        try:
            with urllib.request.urlopen(req, timeout=10, context=ctx) as r:
                body = r.read()
        except urllib.error.HTTPError as e:
            try:
                d = json.loads(e.read())
                why = d.get("error_description") or (d["error"].get("message") if isinstance(d.get("error"), dict) else d.get("error"))
            except (ValueError, KeyError):
                why = ""
            raise SpotifyError(f"{e.code} {why or e.reason}") from None
        try:
            return json.loads(body) if body else {}
        except ValueError:
            return {}  # player calls may answer with plain text

    def _token(self, fields):
        d = self._send(urllib.request.Request("https://accounts.spotify.com/api/token", urlencode(fields).encode()))
        self.auth.update(access_token=d["access_token"], expires=time.time() + d["expires_in"] - 60,
                         refresh_token=d.get("refresh_token") or self.auth.get("refresh_token"), client_id=fields["client_id"])
        self.path.touch(mode=0o600)
        self.path.chmod(0o600)
        self.path.write_text(json.dumps(self.auth))

    def start(self, client_id):
        """Return the Spotify page where the user approves access."""
        if not re.fullmatch(r"[0-9a-f]{32}", client_id):
            raise SpotifyError("That doesn't look like a Client ID. It has 32 letters and numbers.")
        verifier, state = secrets.token_urlsafe(64), secrets.token_urlsafe(24)
        self.login = (client_id, verifier, state)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        return "https://accounts.spotify.com/authorize?" + urlencode({
            "client_id": client_id, "response_type": "code", "redirect_uri": REDIRECT, "state": state, "scope": SCOPES,
            "code_challenge_method": "S256", "code_challenge": challenge})

    def finish(self, code, state):
        login, self.login = self.login, None
        if not login or not secrets.compare_digest(login[2], state or ""):
            raise SpotifyError("This sign-in has expired. Start again.")
        if not code:
            raise SpotifyError("Spotify access wasn't approved.")
        self._token({"grant_type": "authorization_code", "code": code, "redirect_uri": REDIRECT, "client_id": login[0], "code_verifier": login[1]})

    def call(self, path, method="GET", body=None, **query):
        with self.lock:
            if time.time() > self.auth.get("expires", 0):
                self._token({"grant_type": "refresh_token", "refresh_token": self.auth["refresh_token"], "client_id": self.auth["client_id"]})
        url = "https://api.spotify.com/v1" + path + ("?" + urlencode(query) if query else "")
        return self._send(urllib.request.Request(url, json.dumps(body).encode() if body is not None else (b"" if method != "GET" else None),
                                                 {"Authorization": "Bearer " + self.auth["access_token"], "Content-Type": "application/json"}, method=method))

    def find(self, q, n=1):
        """Best matches first. Returns [] when nothing is close, so the caller can try harder."""
        hit = lambda i: {"uri": i["uri"], "name": i["name"], "by": ", ".join(a["name"] for a in i.get("artists", [])[:2]),
                         "album": i.get("album", {}).get("uri")}
        if m := re.fullmatch(r"(.+) by (.+)", q, re.I):
            seen, out = set(), []
            for query in (f"track:{m[1]} artist:{m[2]}", f"{m[1]} {m[2]}"):
                items = [i for i in self.call("/search", q=query, type="track", limit=10)["tracks"]["items"] if i]
                for i in items:
                    key = (i["name"].lower(), i["artists"][0]["name"].lower())
                    if key not in seen and close(m[1], i["name"]) > 0.6 and max(close(m[2], a["name"]) for a in i["artists"]) > 0.6:
                        seen.add(key)
                        out.append(hit(i))
                if out:
                    break
            return out[:n]
        d = self.call("/search", q=q, type="track,artist,album,playlist", limit=5)
        get = lambda k: [i for i in d.get(k, {}).get("items", []) if i]
        artists = [i for i in get("artists") if close(q, i["name"]) > 0.85]
        lists = [hit(i) for i in get("playlists")]
        seen, tracks = set(), []
        for i in get("tracks"):
            key = (i["name"].lower(), i["artists"][0]["name"].lower())
            if key not in seen:
                seen.add(key)
                tracks.append(hit(i))
        if artists:
            return ([hit(artists[0])] + tracks)[:n]
        exact = [t for t in tracks if close(q, t["name"]) > 0.85]
        return (exact + [t for t in tracks if t not in exact] if exact or not MOOD.search(q) else lists + tracks)[:n]

    def playlist(self, name):
        offset, best = 0, (0, None)
        while offset < 500:
            d = self.call("/me/playlists", limit=50, offset=offset)
            for p in filter(None, d["items"]):
                best = max(best, (close(name, p["name"]), p), key=lambda x: x[0])
            offset += 50
            if not d.get("next"):
                break
        return {"uri": best[1]["uri"], "name": best[1]["name"], "by": ""} if best[0] > 0.6 else None

    def liked(self):
        """Start the 50 most recently liked songs on this Mac."""
        uris = [i["track"]["uri"] for i in self.call("/me/tracks", limit=50)["items"] if i.get("track")]
        if not uris:
            return False
        self.call("/me/player/play", "PUT", {"uris": uris}, device_id=self.mac())
        return True

    def mac(self):
        """This computer's Spotify, opening the app if needed."""
        for i in range(16):
            devices = self.call("/me/player/devices")["devices"]
            if mac := next((d for d in devices if d["type"] == "Computer"), None):
                return mac["id"]
            if i == 0:
                subprocess.run(["open", "-g", "-a", "Spotify"], timeout=10)
            time.sleep(0.7)
        raise SpotifyError("Spotify isn't open on this Mac")

    def play(self, uri, name, album=None):
        """Start it and return what is really playing, or None if it never started."""
        track, artist = ":track:" in uri, ":artist:" in uri
        body = {"context_uri": uri} if not track else {"context_uri": album, "offset": {"uri": uri}} if album else {"uris": [uri]}
        self.call("/me/player/play", "PUT", body, device_id=self.mac())  # a song goes on into its album, so "next" works
        for _ in range(12):
            time.sleep(0.35)
            now = self.call("/me/player")
            item = now.get("item")
            if now.get("is_playing") and item and (
                    item["uri"] == uri or close(item["name"], name) > 0.9 if track else
                    any(a["uri"] == uri for a in item.get("artists", [])) if artist else (now.get("context") or {}).get("uri") == uri):
                return {"track": item["name"], "artist": item["artists"][0]["name"] if item.get("artists") else ""}
        return None

    def queue(self, uri):
        self.call("/me/player/queue", "POST", uri=uri)
