"""Jarvis's voices: Kokoro blends, slightly lowered, with a light room effect."""
import numpy as np

# blend of Kokoro voices, speaking speed, pitch (1 = unchanged), room level, metallic doubling
STYLES = {
    "butler": ({"bm_george": 0.6, "bm_lewis": 0.4}, 1.06, 0.96, 0.10, 0.00),
    "deep": ({"bm_lewis": 0.7, "bm_george": 0.3}, 1.08, 0.91, 0.12, 0.00),
    "synthetic": ({"bm_george": 0.5, "bm_daniel": 0.5}, 1.05, 0.96, 0.14, 0.30),
}


def echo(rate):
    """A small, soft room: a third of a second of fading noise, always the same."""
    n = int(rate * 0.32)
    tail = np.random.default_rng(7).standard_normal(n) * np.exp(-np.arange(n) / (rate * 0.06))
    tail[: int(rate * 0.012)] = 0
    tail = np.convolve(tail, np.ones(5) / 5, "same")
    return tail / np.sqrt(np.sum(tail ** 2))


def speak(kokoro, text, style):
    """Return (samples, rate) for one sentence."""
    blend, speed, pitch, room, metal = STYLES[style]
    voice = sum(kokoro.get_voice_style(v) * w for v, w in blend.items())
    dry, rate = kokoro.create(text, voice=voice, speed=speed / pitch, lang="en-gb")
    dry = np.asarray(dry, dtype=np.float64).ravel()
    dry = np.interp(np.arange(0, len(dry) - 1, pitch), np.arange(len(dry)), dry)  # stretch, which lowers the pitch
    if metal:
        for ms, amount in ((7, metal), (13, metal * 0.7)):
            d = int(rate * ms / 1000)
            dry[d:] += dry[:-d].copy() * amount
    ir = echo(rate)
    n = len(dry) + len(ir)
    wet = np.fft.irfft(np.fft.rfft(dry, n) * np.fft.rfft(ir, n), n)
    out = np.pad(dry, (0, len(ir))) + wet * room
    out = np.tanh(out / (np.abs(out).max() + 1e-9) * 1.3)
    return out / np.abs(out).max() * 0.89, rate
