"""Sound for the eight demos, made here: music and effects are synthesized (numpy, scipy), the voice is macOS `say`
(the person, 2026-12-02: "要適合的聲音可以一起放進去mp4?"). Nothing is downloaded.

    python3 make_audio.py yoga|athlete|fighter|ice|archer|house|beach|ktv OUT.wav

yoga: a quiet pad, a singing bowl at each change of pose, a coach calling the poses in Chinese.
athlete: floor music at 120 bpm, the murmur of the hall, shutters, a whoosh and a gasp at each leap, a thud at each
landing, applause after each pass, an announcer at the start and for the score.
fighter: fast drums and a pentatonic tune at 150 bpm, a blow at each hit, the moves called out.
ice: wind, a celesta tune over strings that swells when the palace rises, chimes and cracks at each spell.
archer: a minor-key march, the bow's creak and twang and each hit, the skills called out.
house: an easy tune, footsteps, birds, and the guide speaking.
beach: a plucked tune, surf and gulls, a pop at each touch of the ball, the whistle, a commentator.
ktv: a song given as notes in assets/ktv/song.json (not in the repository), a small dance band; the singing is assets/ktv/voice.s16 (neither is in the repository).
The times follow the timelines in yoga_coach.js (KEYS), athlete.js, fighter.js, ice.js, archer.js (at(...), hit(...)) , house.js (SAYS) and beach.js (RALLY): change them together."""
import os, subprocess, sys, tempfile, wave
import numpy as np
from scipy.signal import butter, lfilter

SR, SECONDS = 44100, 60
N = SR * SECONDS
rng = np.random.default_rng(7)


def t_(n): return np.arange(n) / SR
def note(m): return 440.0 * 2 ** ((m - 69) / 12)
def band(x, lo, hi, order=2):
    b, a = butter(order, [lo / (SR / 2), hi / (SR / 2)], btype='band'); return lfilter(b, a, x)
def low(x, hz, order=2):
    b, a = butter(order, hz / (SR / 2)); return lfilter(b, a, x)
def put(mix, x, at, gain=1.0, pan=0.0):
    i = int(at * SR); n = min(len(x), N - i)
    if n > 0:
        mix[i:i + n, 0] += x[:n] * gain * (1 - max(0, pan)); mix[i:i + n, 1] += x[:n] * gain * (1 + min(0, pan))
def env(n, attack, release):
    e = np.ones(n); a = int(attack * SR); r = int(release * SR)
    e[:a] = np.linspace(0, 1, a); e[-r:] *= np.linspace(1, 0, r); return e


def pad(midi, dur, bright=0.3):
    """a soft chord: a few detuned sines per note, slow in and out"""
    n = int(dur * SR); t = t_(n); x = np.zeros(n)
    for m in midi:
        f = note(m)
        for d in (-0.35, 0, 0.4):
            x += np.sin(2 * np.pi * f * (1 + d / 100) * t + rng.uniform(0, 6.28)) + bright * 0.5 * np.sin(2 * np.pi * 2 * f * (1 + d / 100) * t)
    return x / (3 * len(midi)) * env(n, min(1.5, dur / 3), min(2.0, dur / 3))


def bowl(m, dur=7.0):
    """a singing bowl: a few inharmonic partials that ring out"""
    n = int(dur * SR); t = t_(n); f = note(m); x = np.zeros(n)
    for k, (r, a, d) in enumerate(((1, 1.0, 2.6), (2.71, 0.5, 1.6), (5.2, 0.25, 0.9), (8.1, 0.1, 0.5))):
        x += a * np.sin(2 * np.pi * f * r * t) * np.exp(-t / d) * (1 + 0.15 * np.sin(2 * np.pi * (0.7 + k) * t))
    x[:200] *= np.linspace(0, 1, 200); return x / 1.8


def pluck(m, dur=0.35):
    n = int(dur * SR); t = t_(n); f = note(m)
    x = (np.sin(2 * np.pi * f * t) + 0.4 * np.sign(np.sin(2 * np.pi * f * t)) * np.exp(-t * 14)) * np.exp(-t * 7)
    x[:60] *= np.linspace(0, 1, 60); return x * 0.6


def kick():
    n = int(0.28 * SR); t = t_(n); return np.sin(2 * np.pi * (48 + 90 * np.exp(-t * 30)) * t) * np.exp(-t * 11)
def hat(open_=False):
    n = int((0.16 if open_ else 0.05) * SR); return band(rng.standard_normal(n), 6000, 12000) * np.exp(-t_(n) * (22 if open_ else 70)) * 0.5
def snare():
    n = int(0.2 * SR); t = t_(n); return (band(rng.standard_normal(n), 1200, 7000) * np.exp(-t * 20) + 0.5 * np.sin(2 * np.pi * 190 * t) * np.exp(-t * 28)) * 0.7
def bass(m, dur):
    n = int(dur * SR); t = t_(n); f = note(m); return low(np.sign(np.sin(2 * np.pi * f * t)) * 0.5 + np.sin(2 * np.pi * f * t), 500) * env(n, 0.005, 0.05) * 0.5


def crowd_bed(n, level=1.0):
    """the murmur of a full hall: slow-moving band-limited noise"""
    x = band(rng.standard_normal(n), 180, 1400) + 0.5 * band(rng.standard_normal(n), 1500, 4500)
    slow = low(rng.standard_normal(n), 0.4) ; slow = 1 + 0.5 * slow / (np.abs(slow).max() + 1e-9)
    return x * slow * 0.05 * level


def applause(dur, people=260, swell=0.6):
    """claps: many short noise bursts at random times, a crowd rising and falling"""
    n = int(dur * SR); x = np.zeros(n); t = t_(n)
    shape = np.minimum(1, t / swell) * np.minimum(1, (dur - t) / (dur * 0.45))
    clap = lambda: band(rng.standard_normal(int(0.012 * SR)), rng.uniform(900, 1600), rng.uniform(2500, 4200)) * np.exp(-np.arange(int(0.012 * SR)) / (0.003 * SR))
    for _ in range(people):
        rate = rng.uniform(3.2, 5.2); ph = rng.uniform(0, 1 / rate); g = rng.uniform(0.3, 1.0)
        for k in range(int(dur * rate)):
            at = ph + k / rate + rng.normal(0, 0.012)
            if 0 <= at < dur - 0.02 and rng.random() < shape[int(at * SR)]:
                c = clap(); i = int(at * SR); x[i:i + len(c)] += c * g
    return (x + band(rng.standard_normal(n), 300, 3000) * shape * 0.25) / 6.0


def cheer(dur):
    """a rising 'ooh' from the stands: formant-like filtered noise"""
    n = int(dur * SR); t = t_(n); x = band(rng.standard_normal(n), 350, 900, 2) + 0.6 * band(rng.standard_normal(n), 900, 2400, 2)
    return x * np.sin(np.pi * np.minimum(1, t / dur)) ** 1.5 * 0.5
def whoosh(dur=0.5):
    n = int(dur * SR); t = t_(n); return band(rng.standard_normal(n), 400, 3000) * np.sin(np.pi * t / dur) ** 2 * 0.35
def thud():
    n = int(0.18 * SR); t = t_(n); return (np.sin(2 * np.pi * (70 + 50 * np.exp(-t * 40)) * t) * np.exp(-t * 22) + low(rng.standard_normal(n), 400) * np.exp(-t * 35) * 0.5) * 0.8
def shutter():
    n = int(0.03 * SR); return band(rng.standard_normal(n), 3000, 9000) * np.exp(-t_(n) * 180) * 0.25


def say(text, voice, rate=None):
    """a spoken line (macOS `say`), as a mono float array at SR"""
    d = tempfile.mkdtemp(); a = os.path.join(d, 'a.aiff'); w = os.path.join(d, 'a.wav')
    subprocess.run(['say', '-v', voice, '-o', a] + (['-r', str(rate)] if rate else []) + [text], check=True)
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', a, '-ar', str(SR), '-ac', '1', w], check=True)
    f = wave.open(w); x = np.frombuffer(f.readframes(f.getnframes()), np.int16).astype(np.float64) / 32768; f.close()
    return x / (np.abs(x).max() + 1e-9)


def duck(mix, voice_track, depth=0.55):
    """the music steps back while someone speaks"""
    level = low(np.abs(voice_track), 4); level = np.clip(level / (level.max() + 1e-9) * 6, 0, 1)
    return mix * (1 - depth * level)[:, None]


def yoga():
    music = np.zeros((N, 2)); voice = np.zeros((N, 2))
    chords = [[57, 64, 67, 71], [53, 60, 64, 69], [48, 55, 64, 67], [55, 62, 66, 71]]          # Am9, Fmaj7, C, G
    for k in range(8):
        put(music, pad(chords[k % 4], 9.0), k * 7.5, 0.22, pan=0.15 * (-1) ** k); put(music, pad([chords[k % 4][0] - 12], 9.0, 0.1), k * 7.5, 0.10)
    for k, at in enumerate((0.5, 8.0, 15.5, 21.5, 27.5, 32.0, 37.5, 43.0, 50.0, 57.6)):
        put(music, bowl((69, 76, 72, 81, 74)[k % 5]), at, 0.22, pan=0.4 * (-1) ** k)
    music += np.stack([low(rng.standard_normal(N), 300) * 0.006] * 2, 1)                          # the air of a quiet room
    lines = [(0.3, '歡迎，我們開始。'), (5.3, '吸氣，手臂上舉。'), (7.6, '側彎。'), (11.1, '換邊。'), (14.8, '吐氣，前彎。'), (20.9, '吸氣，後彎。'),
             (26.8, '扭轉。'), (31.4, '戰士二。'), (36.9, '換邊。'), (42.4, '樹式，保持平衡。'), (49.4, '單腳平衡。'), (53.0, '輕輕跳躍。'), (57.4, '很好，謝謝大家。')]
    for at, text in lines:
        put(voice, say(text, 'Meijia', 165), at, 0.8)
    out = duck(music, voice.mean(1), 0.5) + voice
    return out


def athlete():
    music = np.zeros((N, 2)); fx = np.zeros((N, 2)); voice = np.zeros((N, 2))
    bpm = 120; beat = 60 / bpm; start = 4.0
    prog = [[57, 60, 64], [53, 57, 60], [48, 52, 55], [55, 59, 62]]                                 # Am F C G
    b = 0
    while start + b * beat < 48.4:
        at = start + b * beat; bar = b // 4; ch = prog[bar % 4]; quiet = 12.5 < at < 15.5 or 27.5 < at < 32.5 or 38.5 < at < 40.5   # the turns and the floor work: lighter
        if not quiet:
            if b % 4 in (0, 2): put(music, kick(), at, 0.6)
            if b % 4 in (1, 3): put(music, snare(), at, 0.45)
            put(music, hat(), at + beat / 2, 0.3, pan=0.3); put(music, hat(b % 4 == 3), at, 0.2, pan=-0.3)
            put(music, bass(ch[0] - 24, beat * 0.9), at, 0.36)
        for k in range(2):
            put(music, pluck(ch[(b * 2 + k) % 3] + (12 if (b + k) % 4 == 0 else 0)), at + k * beat / 2, 0.28 if not quiet else 0.2, pan=0.5 * (-1) ** (b + k))
        if b % 4 == 0: put(music, pad([m + 12 for m in ch], beat * 4.2, 0.5), at, 0.22)
        b += 1
    put(music, pad([57, 64, 69, 76], 4.5, 0.6), 48.4, 0.5)                                         # the last chord
    fx += np.stack([crowd_bed(N), crowd_bed(N)], 1)
    for at, dur, g in ((1.4, 2.6, 0.5), (10.2, 2.6, 0.7), (18.9, 1.6, 0.45), (25.5, 2.4, 0.65), (36.8, 2.4, 0.65), (45.6, 2.6, 0.8), (48.2, 3.6, 0.9), (56.4, 3.6, 1.0)):
        put(fx, applause(dur), at, g, pan=0.2); put(fx, applause(dur, 180), at + 0.05, g * 0.8, pan=-0.2)
    for at in (9.0, 17.5, 18.5, 23.7, 24.7, 35.7, 44.4, 50.3):
        put(fx, whoosh(), at, 0.5); put(fx, cheer(0.9), at + 0.05, 0.25)
    for at in (8.05, 8.4, 8.7, 10.12, 18.12, 18.85, 23.25, 24.5, 25.4, 34.7, 36.7, 43.4, 45.45):
        put(fx, thud(), at, 0.7)
    for _ in range(90):
        put(fx, shutter(), rng.uniform(0, 60), rng.uniform(0.3, 1.0), pan=rng.uniform(-0.8, 0.8))
    put(fx, cheer(2.5), 56.2, 0.5)
    put(voice, say('Now on floor exercise: Luna.', 'Samantha', 170), 0.4, 0.7)
    put(voice, say('Fourteen point three three three!', 'Samantha', 175), 57.3, 0.75)
    hall = np.zeros_like(voice)                                                                     # a hall's echo on the announcer
    for d, g in ((0.11, 0.35), (0.23, 0.22), (0.37, 0.12)):
        k = int(d * SR); hall[k:] += voice[:-k] * g
    return duck(music * 0.9 + fx, voice.mean(1), 0.45) + voice + hall


def blow(size=1.0):
    """a blow of a fighting game: a crack and a short low thump"""
    n = int(0.22 * SR); t = t_(n); return (band(rng.standard_normal(n), 700, 5000) * np.exp(-t * 45) * 1.2 + np.sin(2 * np.pi * (60 + 120 * np.exp(-t * 35)) * t) * np.exp(-t * 20)) * 0.6 * min(1.6, 0.6 + 0.4 * size)
def zither(m, dur=0.5):
    """a plucked string, like a guzheng: bright at first, the pitch settling"""
    n = int(dur * SR); t = t_(n); f = note(m) * (1 + 0.008 * np.exp(-t * 25)); ph = 2 * np.pi * np.cumsum(f) / SR
    return sum(np.sin(k * ph) * np.exp(-t * (4 + 3 * k)) / k for k in range(1, 7)) * 0.5
def gong(dur=3.0):
    n = int(dur * SR); t = t_(n); return sum(a * np.sin(2 * np.pi * f * t + rng.uniform(0, 6)) * np.exp(-t * d) for f, a, d in ((98, 1, 1.2), (147, .7, 1.5), (211, .6, 1.8), (293, .4, 2.2), (431, .3, 3), (612, .2, 4))) * 0.4


def fighter_hits():
    """(second, size) of each hit, as fighter.js has them"""
    return [(5.95, .6), (6.3, 1.1), (6.75, 1.1), (7.1, 1.2), (7.58, 1.5), (14.15, 1.1), (14.5, 1.4), (14.98, .6), (15.2, .9), (15.42, .9), (15.9, 1.6), (17.05, 1.5), (17.46, 1), (17.98, .6), (18.55, 1.2),
            (31.3, 1.3), (31.7, 1.2), (32.85, .6), (33.2, 1.1), (33.6, 1.2), (34.08, 1.4), (34.65, 1.6), (40.85, .6), (41.05, 1), (41.25, 1), (41.45, 1), (42.15, 1.5), (43.58, .6), (43.92, 1.2), (44.42, 2), (46.02, 3)]      # the last in slow motion: 0.12 s later on the screen


# the parts of fighter.js's timeline that the film shows, joined (CUTS there)
FIGHT_CUTS = [(3.0, 4.7), (5.3, 8.2), (13.5, 19.5), (30.6, 35.9), (38.4, 49.4), (51.0, 54.1)]
def on_screen(t):
    """the second of the film at which the timeline's second t shows, or None"""
    s = 0.0
    for a, b in FIGHT_CUTS:
        if a <= t < b: return s + t - a
        s += b - a
def on(mix, x, at, *a, **k):
    s = on_screen(at)
    if s is not None: put(mix, x, s, *a, **k)


def fighter():
    music = np.zeros((N, 2)); fx = np.zeros((N, 2)); voice = np.zeros((N, 2))
    beat = 60 / 150; penta = [57, 60, 62, 64, 67, 69, 72, 74, 76]; tune = [5, 6, 7, 5, 4, 5, 2, 3, 5, 7, 8, 7, 6, 5, 4, 5]; roots = [45, 45, 41, 43]
    b = 0
    start, end, quiet = on_screen(4.2), on_screen(45.7), (on_screen(38.5), on_screen(40.2))
    while start + b * beat < end:
        at = start + b * beat; hush = quiet[0] < at < quiet[1]
        if not hush:
            if b % 2 == 0: put(music, kick(), at, 0.6)
            if b % 4 == 2: put(music, snare(), at, 0.45)
            put(music, hat(), at + beat / 2, 0.28, pan=0.3); put(music, bass(roots[b // 8 % 4] - 12, beat * 0.45), at, 0.4); put(music, bass(roots[b // 8 % 4], beat * 0.45), at + beat / 2, 0.3)
        m = tune[b % 16]
        if not hush: put(music, zither(penta[m]), at, 0.42, pan=-0.3)
        if b % 3 == 0 and not hush: put(music, zither(penta[max(0, m - 2)] + 12, 0.35), at + beat / 2, 0.25, pan=0.4)
        b += 1
    for i in range(16): put(music, zither(penta[i % 9] + 12 * (i // 9), 0.6), i * 0.07, 0.3, pan=0.5 - i / 16)
    for k, m in enumerate([5, 6, 7, 8, 8, 7, 8]): on(music, zither(penta[m] + 12, 1.2), 51.2 + k * 0.4, 0.5); on(music, pad([57, 64, 69], 1.2, 0.5), 51.2 + k * 0.4, 0.12)
    on(fx, gong(), 3.95, 0.8); on(fx, gong(4), 46.1, 0.9)
    for at, size in fighter_hits(): on(fx, whoosh(0.16), at - 0.1, 0.4); on(fx, blow(size), at, 0.9, pan=0.15)
    for at in (13.75, 16.7, 32.25, 41.8, 45.4): on(fx, whoosh(0.25), at, 0.8)       # kicks that miss
    n = int(1.7 * SR); on(fx, np.sin(2 * np.pi * np.cumsum(np.linspace(120, 900, n)) / SR) * np.linspace(0, 1, n) ** 2 * 0.3, 38.5, 0.8)      # the charge
    for at in (35.75, 42.6, 51.75, 52.5, 53.25): on(fx, thud(), at, 0.5)
    for at, loud in ((19.0, 0.9), (35.55, 1.0), (47.65, 1.2), (47.82, 0.6)): on(fx, thud(), at, loud, pan=0.4)       # the opponent falls
    for at, text, who, rate in ((3.0, 'Round one', 'Samantha', 190), (3.95, 'Fight!', 'Samantha', 190), (47.3, 'K O!', 'Samantha', 150), (51.3, 'You win!', 'Samantha', 180)):
        on(voice, say(text, who, rate), at, 0.8)
    for at, text in ((14.5, '百裂腳！'), (34.3, '天昇腳！'), (38.7, '奧義，鳳翼扇！'), (45.5, '喝！'), (55.8, '太好了！謝謝！')):
        on(voice, say(text, 'Meijia', 230), at, 0.85)
    return (duck(music * 0.8 + fx, voice.mean(1), 0.35) + voice)[:round(SR * sum(b - a for a, b in FIGHT_CUTS))]


def celesta(m, dur=1.6):
    n = int(dur * SR); t = t_(n); f = note(m)
    x = (np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * 4 * f * t) * np.exp(-t * 6) + 0.2 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t * 3)) * np.exp(-t * 2.6)
    x[:80] *= np.linspace(0, 1, 80); return x * 0.5
def strings(midi, dur):
    """a string section: detuned saws, filtered, with a slow vibrato"""
    n = int(dur * SR); t = t_(n); x = np.zeros(n)
    for m in midi:
        for d in (-0.4, -0.15, 0.2, 0.45):
            ph = 2 * np.pi * np.cumsum(note(m) * (1 + d / 100) * (1 + 0.003 * np.sin(2 * np.pi * rng.uniform(4.6, 5.6) * t + rng.uniform(0, 6)))) / SR
            x += sum(np.sin(k * ph) / k for k in range(1, 7))
    return low(x, 2600) / (4 * len(midi)) * env(n, min(0.7, dur / 4), min(0.9, dur / 3))
def choir(m, dur):
    """a far 'ah': a voice-like tone with two formants"""
    n = int(dur * SR); t = t_(n); x = np.zeros(n)
    for d in (-0.5, 0, 0.6):
        ph = 2 * np.pi * np.cumsum(note(m) * (1 + d / 100) * (1 + 0.005 * np.sin(2 * np.pi * 5.1 * t + d * 9))) / SR; x += sum(np.sin(k * ph) / k for k in range(1, 12))
    return (band(x, 650, 1000) + 0.5 * band(x, 1050, 1450) + 0.3 * low(x, 500)) * env(n, min(0.6, dur / 3), min(0.8, dur / 3)) * 0.4
def shimmer(dur=1.4, n_=34, up=True):
    """a handful of tiny bells running up, like frost forming"""
    x = np.zeros(int((dur + 1.2) * SR)); scale = [84, 86, 88, 91, 93, 96, 98, 100, 103, 105]
    for k in range(n_):
        at = dur * k / n_ + rng.uniform(0, 0.03); m = scale[int((k if up else n_ - k) / n_ * 9.5) % 10]; b = celesta(m, 0.9) * rng.uniform(0.4, 1); i = int(at * SR); x[i:i + len(b)] += b[:len(x) - i]
    return x * 0.3
def crack(size=1.0):
    """ice forming: a run of sharp clicks over a low creak"""
    n = int(0.9 * SR); x = np.zeros(n)
    for _ in range(int(26 * size)):
        i = int(abs(rng.normal(0, 0.28)) * SR); c = band(rng.standard_normal(500), rng.uniform(1500, 3500), rng.uniform(5000, 11000)) * np.exp(-np.arange(500) / 60)
        if i + 500 < n: x[i:i + 500] += c * rng.uniform(0.3, 1)
    t = t_(n); return (x + 0.35 * np.sin(2 * np.pi * (70 + 60 * np.exp(-t * 12)) * t) * np.exp(-t * 9)) * 0.7


def ice():
    """The ice song: words and tune of this project (ice_song.json), the chorus where the dress grows; the sung voice is assets/ice/voice.s16 (not in the repo), or the celesta sings it."""
    import json
    here = os.path.dirname(os.path.abspath(__file__)); s = json.load(open(os.path.join(here, 'ice_song.json'), encoding='utf-8')); key = s.get('key', 0); beat = 60 / s['bpm']
    music = np.zeros((N, 2)); fx = np.zeros((N, 2)); voice = np.zeros((N, 2)); bar = 3 * beat                         # 25 bars of three beats
    Em, C, G, D = [52, 59, 64, 67], [48, 55, 64, 67], [55, 59, 62, 67], [50, 57, 62, 66]
    prog = [Em, C, Em, C, G, D, Em, C, G, D, C, D, Em, C, D, G, D, Em, C, G, D, C, D, C, G]; sung = os.path.join(here, 'assets', 'ice', 'voice.s16'); tune = []
    for l in s['lines']:
        b = l['start']
        for q in l['notes']:
            for m, d in q[1]: tune.append((b * beat, m + key, d * beat)); b += d
    for b in range(25):
        at = b * bar; ch = [m + key for m in prog[b]]; big = 1.0 if 15 <= b < 23 else 0.75 if 10 <= b < 15 else 0.5
        put(music, strings([m + (12 if big == 1.0 else 0) for m in ch[1:]], bar + 0.7), at, 0.30 * big, pan=0.2); put(music, strings([ch[0] - 12], bar + 0.5), at, 0.32 * big, pan=-0.2)
        for k in range(6): put(music, celesta(ch[[0, 1, 2, 3, 2, 1][k]] + 24, 1.2), at + k * bar / 6, 0.15 if b >= 2 else 0.2, pan=0.5 * (-1) ** k)
        if 10 <= b < 23: put(music, bass(ch[0] - 24, bar * 0.8), at, 0.18 * big)
        if 15 <= b < 23:
            put(music, choir(ch[3], bar), at, 0.16); put(music, kick(), at, 0.35)
            for k in (1, 2): put(music, hat(), at + k * beat, 0.08, pan=.3)
    for at, m, d in tune: put(music, strings([m], d + 0.3), at, 0.12 if 36 <= at < 55 else 0.05)
    for k, m in enumerate((71, 74, 78)): put(music, celesta(m + key, 1.5), k * beat + bar, 0.3)
    if os.path.exists(sung):
        x = np.fromfile(sung, '<i2') / 32768; n = int(0.02 * SR); lev = np.sqrt(np.convolve(x ** 2, np.ones(4 * n) / (4 * n), 'same')); x = x * np.minimum(1, (0.16 / (lev + 1e-4))) ** 0.4; put(voice, x / np.abs(x).max(), 0, 1.0)
    else:
        for at, m, d in tune: put(voice, celesta(m, 1.8), at, 0.42, pan=-0.1)
    wind = band(rng.standard_normal(N), 250, 900); gust = low(rng.standard_normal(N), 0.35); gust = 0.6 + 0.6 * gust / np.abs(gust).max(); wind *= gust * 0.07 * np.interp(t_(N), [0, 6, 14, 50, 57, 60], [1.3, 0.8, 0.4, 0.3, 0.9, 1.3])
    fx += np.stack([wind, np.roll(wind, 900)], 1)
    for k in range(8): put(fx, band(rng.standard_normal(int(.16 * SR)), 1200, 5000) * np.hanning(int(.16 * SR)), 0.5 + k * 0.55, 0.16)      # steps in the snow
    for at, pan in ((5.9, -.3), (7.6, .2), (36.2, 0), (37.6, .3), (39.0, -.3), (41.0, 0), (53.0, 0)): put(fx, shimmer(), at, 0.8, pan)
    for at, pan in ((8.95, -.4), (11.45, .4), (13.85, 0), (47.45, -.4), (48.45, .4), (49.5, 0), (53.95, 0)): put(fx, whoosh(1.1), at - 0.1, 1.3, pan); put(fx, shimmer(0.9, 26), at, 0.8, pan)
    for at, pan in ((9.75, -.4), (12.25, .4), (14.7, 0), (33.0, 0), (48.35, -.4), (49.35, .4), (50.25, 0)): put(fx, blow(1.2), at, 0.35, pan); put(fx, shimmer(1.6, 40, up=False), at, 0.9, pan)
    put(fx, thud(), 16.45, 1.5); put(fx, crack(2.2), 16.47, 1.2)
    for k in range(6): put(fx, crack(0.7), 17.0 + k * 0.35, 0.6 - 0.08 * k, pan=0.6 * (-1) ** k)
    for k in range(6): put(fx, crack(1.2), 20.6 + k * 0.16, 0.8, pan=0.6 * (-1) ** k)
    for k in range(12): put(fx, crack(1.4), 24.0 + k * 0.45, 0.7, pan=0.6 * (-1) ** k); put(fx, thud(), 24.0 + k * 0.45, 0.5)
    for k in range(12): put(fx, crack(0.5), 54.4 + k * 0.1, 0.35, pan=0.7 * (-1) ** k)
    n = int(1.6 * SR); put(fx, whoosh(1.6), 38.8, 1.2); put(music, pad([67, 71, 74, 79], 5.0, 0.5), 40.2, 0.35); put(fx, shimmer(1.8, 50), 40.2, 1.0)
    music *= 0.6; fx *= 0.55; wet = music + fx * 0.5 + voice * 0.9; echo = np.zeros_like(wet)                                                # a wide hall
    for d, g in ((0.09, .28), (0.17, .22), (0.29, .18), (0.43, .13), (0.61, .09), (0.83, .06)): k = int(d * SR); echo[k:] += wet[:-k][:, ::-1] * g
    return music + fx + voice + echo


def song():
    """the beat, (second, [(midi, seconds)...], char) of every syllable of assets/ktv/song.json, and its key shift in semitones"""
    import json
    s = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'assets', 'ktv', 'song.json'), encoding='utf-8')); beat = 60 / s['bpm']; notes = []
    for line in s['lines']:
        b = line['start']
        for q in line['notes']:
            notes.append((b * beat, [(m + s.get('key', 0), d * beat) for m, d in q[1]], q[3] if len(q) > 3 else q[0])); b += sum(d for _, d in q[1])
    return beat, notes, s.get('key', 0)


def ktv():
    beat, notes, key = song(); music = np.zeros((N, 2)); voice = np.zeros((N, 2)); bar = 4 * beat
    I, IV, V_ = ([m + key for m in c] for c in ([50, 54, 57], [55, 59, 62], [57, 61, 64])); verse = [(I, I), (I, V_), (I, IV), (V_, V_), (I, I), (V_, V_), (I, IV), (V_, I)]; prog = verse[4:] + verse + verse + verse[6:] + [(I, I)]
    for b, pair in enumerate(prog):
        for half in (0, 1):                                                                        # a dance band: bass on the beat, guitar and brushes after it
            ch = pair[half]; at = b * bar + half * 2 * beat; loud = 0.7 if b < 4 else 1.0
            if b == len(prog) - 1: break
            put(music, bass(ch[0] - 12, beat * 0.8), at, 0.34); put(music, bass(ch[2] - 24, beat * 0.8), at + beat, 0.20); put(music, kick(), at, 0.26 * loud)
            for m in ch: put(music, zither(m + 12, 0.28), at + beat, 0.20 * loud, pan=-0.35); put(music, zither(m + 12, 0.2), at + 1.5 * beat, 0.12 * loud, pan=-0.35)
            put(music, snare(), at + beat, 0.15 * loud); put(music, hat(), at, 0.10, pan=.4); put(music, hat(), at + .67 * beat, 0.07, pan=.4); put(music, hat(), at + beat, 0.13, pan=.4)
            put(music, strings([m + 12 for m in ch], 2 * beat + .3), at, 0.16 * loud, pan=.2)
    t0 = notes[0][0]; say_ = lambda at, tune, g, f: [put(music, f(m + 12 * (f is celesta), d + .06), at + sum(x for _, x in tune[:k]), g, pan=.2) for k, (m, d) in enumerate(tune)]
    cd = [n for n in notes if t0 + 16 * beat - .01 <= n[0] < t0 + 32 * beat - .01]                 # the band plays the last two lines first
    for at, tune, _ in cd: say_(at - t0 - 16 * beat, tune, 0.34, flute)
    for k in range(9):                                                                             # and answers at the end of every line
        for q, m in enumerate((74, 78, 81) if k % 2 else (69, 73, 76)): put(music, celesta(m + key, .7), t0 + (8 * k + 7 + q / 3) * beat, 0.2, pan=.4)
    end_ = notes[-1][0] + sum(d for _, d in notes[-1][1])
    put(music, strings([m + key for m in (50, 57, 62, 66, 69)], 2.8), end_, 0.5)
    for k, m in enumerate((74, 78, 81, 86)): put(music, celesta(m + key, 2.0), end_ + k * 0.11, 0.3)
    x = np.fromfile(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'assets', 'ktv', 'voice.s16'), '<i2') / 32768            # 60 s, 44.1 kHz, mono
    n = int(0.02 * SR); lev = np.sqrt(np.convolve(x ** 2, np.ones(4 * n) / (4 * n), 'same')); x = x * np.minimum(1, (0.16 / (lev + 1e-4))) ** 0.4        # even out loud and soft a little
    put(voice, x / np.abs(x).max(), 0, 0.85)
    wet = np.zeros_like(voice)                                                                    # the echo every KTV room has
    for d, g in ((0.045, .20), (0.085, .16), (0.14, .13), (0.26, .18), (0.52, .08)): k = int(d * SR); wet[k:, 0] += voice[:-k, 0] * g; wet[int(k * 1.07):, 1] += voice[:-int(k * 1.07), 1] * g
    fx = np.zeros((N, 2))
    for p in (.25, -.25): put(fx, applause(3.2, 120), 56.7, 0.45, pan=p)
    return music * 0.55 + (voice + low(wet.T, 5000).T) * 0.95 + fx


def flute(m, dur):
    n = int(dur * SR); t = t_(n); ph = 2 * np.pi * np.cumsum(note(m) * (1 + 0.006 * np.sin(2 * np.pi * 5 * t) * np.clip((t - .2) / .3, 0, 1))) / SR
    return (np.sin(ph) + 0.28 * np.sin(2 * ph) + 0.1 * np.sin(3 * ph) + 0.04 * band(rng.standard_normal(n), 1500, 5000)) * env(n, min(.06, dur / 4), min(.15, dur / 3)) * 0.6


def archer():
    """The elf archer: a minor-key march on strings, choir, flute and drums, with every bow shot and hit on its frame (the times are those of archer.js)."""
    music = np.zeros((N, 2)); fx = np.zeros((N, 2)); beat = 0.5; bar = 2.0
    prog = [[50, 57, 62, 65], [46, 53, 58, 62], [53, 57, 60, 65], [48, 55, 60, 64]]                 # Dm Bb F C
    tune = [[74, 77, 81, 79], [77, 74, 70, 74], [72, 77, 81, 84], [79, 76, 72, 76], [74, 81, 86, 84], [82, 81, 77, 74], [77, 81, 84, 81], [79, 84, 88, 85]]
    for b in range(30):
        at = b * bar; ch = prog[b % 4] if b < 27 else [50, 57, 62, 66]; fight = 4 <= b < 14 or 16 <= b < 23; calm = b < 4 or b >= 26
        put(music, strings(ch[1:], bar + 0.5), at, 0.24 if calm else 0.3, pan=0.2); put(music, strings([ch[0] - 12], bar + 0.4), at, 0.3, pan=-0.2)
        if calm or b in (14, 15):
            for k in range(4): put(music, celesta(ch[k] + 12, 1.2), at + k * beat, 0.16, pan=0.4 * (-1) ** k)
        if b >= 1 and b < 29 and b not in (14, 15, 23, 24):
            for k, m in enumerate(tune[b % 8]):
                put(music, flute(m, beat + .1), at + k * beat, 0.22 if b >= 27 or b < 4 else 0.16, pan=-.2)
                if fight: put(music, strings([m], beat + .25), at + k * beat, 0.24)
        if fight:
            for k in range(8): put(music, pluck(ch[[0, 2, 1, 2, 3, 2, 1, 2][k]] + 12), at + k * beat / 2, 0.14, pan=.4 * (-1) ** k); put(music, hat(), at + k * beat / 2, 0.06)
            for k in (0, 1.5, 2): put(music, kick(), at + k * beat, 0.5)
            for k in (1, 3): put(music, snare(), at + k * beat, 0.16)
            put(music, bass(ch[0] - 12, bar * .9), at, 0.2)
        if b >= 16 and b < 27: put(music, choir(ch[2] + 12, bar), at, 0.2)
    for k in range(13): put(music, kick(), 46.6 + 3.2 * (1 - .84 ** k) / (1 - .84 ** 13), 0.3 + .04 * k)  # the ultimate is being drawn
    night = low(band(rng.standard_normal(N), 200, 800), 700) * 0.05; fx += np.stack([night, np.roll(night, 700)], 1)
    rapid = [18.0, 18.38, 18.76, 19.14, 19.52, 19.9, 38.4, 38.78, 39.16, 39.54]; single = [11.0, 12.2, 13.4, 36.0, 37.2, 41.7, 43.4, 44.2]
    def twang(g=1.0):
        n = int(.35 * SR); t = t_(n); return (np.sin(2 * np.pi * 180 * t * (1 - .2 * t)) * np.exp(-t * 16) + .5 * np.sin(2 * np.pi * 367 * t) * np.exp(-t * 24) + .4 * band(rng.standard_normal(n), 1500, 6000) * np.exp(-t * 40)) * g
    def creak(d):
        n = int(d * SR); t = t_(n); ph = np.cumsum(30 + 40 * t / d) / SR; return band((np.modf(ph)[0] < .06).astype(float), 500, 2600) * np.hanning(n)
    for at in single + rapid + [25.4, 27.6]:
        fan = at in (25.4, 27.6); put(fx, twang(), at, 0.8); put(fx, whoosh(.35), at, 1.0 if not fan else 1.8, .3); put(fx, blow(.8), at + .32, 0.4, .4); put(fx, shimmer(.5, 10), at + .32, 0.35, .4)
        if at not in rapid: put(fx, creak(.6), at - .7, 0.35)
        if fan: put(fx, shimmer(1.0, 30), at - .7, 0.6); put(fx, crack(.8), at + .32, 0.5, .3)
    for at in (13.75, 20.3, 28.0): put(fx, shimmer(1.2, 26, up=False), at, 0.6, .3)
    for at in (17.0, 24.2, 46.6): put(fx, gong(1.2), at, 0.16)
    n = int(2.2 * SR); t = t_(n); growl = band(np.sign(np.sin(2 * np.pi * np.cumsum(58 - 8 * t + 5 * np.sin(2 * np.pi * 7 * t)) / SR)) + rng.standard_normal(n) * .8, 60, 700) * np.hanning(n)
    for at in (29.9, 32.4, 39.8): put(fx, growl, at, 0.5)
    for k in range(3): put(fx, thud(), 30.2 + k * .7, 1.2)
    for a, b in ((33.2, 34.15), (40.4, 41.25)): put(fx, whoosh(b - a), a, 1.3); put(fx, thud(), b, 1.5); put(fx, crack(1.4), b, 0.5)
    put(fx, creak(2.4), 47.4, 0.5); put(fx, shimmer(3.2, 90), 46.7, 0.9); put(fx, twang(1.4), 50.0, 1.2); put(fx, whoosh(1.7), 50.0, 2.2)
    for k in range(4): put(fx, thud(), 51.7 + k * .12, 2.0 - .4 * k)
    put(fx, crack(2.4), 51.7, 1.2); put(fx, shimmer(2.6, 90, up=False), 51.8, 1.1); put(fx, gong(4.0), 51.7, 0.4)
    for k, m in enumerate((74, 78, 81, 86, 90)): put(music, celesta(m, 2.5), 54.4 + k * .14, 0.3)
    wet = music + fx * 0.5; echo = np.zeros_like(wet)
    for d, g in ((0.08, .22), (0.15, .18), (0.27, .13), (0.41, .09)): k = int(d * SR); echo[k:] += wet[:-k][:, ::-1] * g
    voice = np.zeros((N, 2))
    for at, text in ((17.2, '疾風連箭'), (24.3, '月輪扇射'), (28.1, '五連擊倒'), (46.7, '破曉神箭'), (52.9, '魔王討伐')): put(voice, say(text, 'Meijia', 210), at, 0.8)
    return duck(music + fx + echo, voice.mean(1), 0.35) + voice


def house():
    """The house tour: a warm, easy tune (celesta, zither, soft strings), footsteps, birds by day and crickets at dusk, the guide speaking (the times and words are SAYS in house.js)."""
    music = np.zeros((N, 2)); fx = np.zeros((N, 2)); voice = np.zeros((N, 2)); beat = 60 / 96; bar = 4 * beat
    prog = [[48, 55, 59, 64], [45, 52, 55, 60], [53, 57, 60, 64], [55, 59, 62, 65]]; tune = [[76, 79, 83], [81, 79, 76], [77, 76, 72], [74, 79, 77]]     # Cmaj7 Am7 Fmaj7 G7
    for b in range(24):
        at = b * bar; ch = prog[b % 4] if b < 23 else [48, 55, 59, 64]
        put(music, strings(ch[1:], bar + .4), at, 0.16, pan=.2); put(music, bass(ch[0] - 12, bar * .45), at, 0.18); put(music, bass(ch[0] - 5, beat), at + 2.5 * beat, 0.12)
        for k in range(8): put(music, zither(ch[[0, 2, 1, 3, 2, 3, 1, 2][k]] + 12, .5), at + k * beat / 2, 0.14, pan=.35 * (-1) ** k)
        if b > 0:
            for k, m in enumerate(tune[b % 4]): put(music, celesta(m, 1.4), at + (0, 1.5, 3)[k] * beat, 0.22, pan=-.2)
        if 1 <= b < 22:
            for k in range(4): put(music, hat(), at + (k + .5) * beat, 0.05, pan=.3)
            put(music, kick(), at, 0.18); put(music, kick(), at + 2 * beat, 0.14)
    for a, b, n in ((0.2, 1.9, 4), (15.2, 17.0, 5), (25.7, 27.3, 4), (33.7, 35.2, 4), (39.0, 40.2, 3), (43.2, 44.4, 3), (49.7, 51.0, 3)):
        for k in range(n): put(fx, low(thud(), 300), a + (b - a) * k / n, 0.10)
    put(fx, whoosh(1.2), 8.5, 0.8); put(fx, shimmer(1.2, 20), 9.0, 0.3)
    for k in range(26):                                                                            # birds
        at = float(rng.uniform(0, 14) if k < 18 else rng.uniform(34, 42)); n = int(.12 * SR); t = t_(n); f0 = rng.uniform(2600, 3800)
        for q in range(3): put(fx, np.sin(2 * np.pi * np.cumsum(f0 + 500 * np.sin(2 * np.pi * 14 * t)) / SR) * np.hanning(n), at + q * .15, 0.025, pan=float(rng.uniform(-.8, .8)))
    n = int(10.5 * SR); t = t_(n); put(fx, np.sin(2 * np.pi * 4300 * t) * np.clip(np.sin(2 * np.pi * 28 * t), 0, 1) * (np.sin(2 * np.pi * .9 * t) > 0) * .02, 49.5, 1.0, .4)
    for at, text in (
            (1.6, '歡迎光臨！今天帶大家看一棟有庭院、有泳池的現代住宅。'),
            (8.6, '室內大約三十八坪，客廳、廚房、主臥和浴室，都在同一層。'),
            (15.6, '先看客廳。一整面落地窗，白天不開燈也很明亮。'),
            (21.0, '沙發後面就是廚房，一家人說話都聽得到。'),
            (26.4, '廚房是開放式的，中島可以做菜，也可以和家人一起吃早餐。'),
            (34.2, '主臥面對庭院，早上醒來，第一眼就是綠色。'),
            (39.0, '衣櫃做到天花板，收納空間很夠。'),
            (44.0, '浴室有獨立浴缸，下班回家泡個澡，最放鬆了。'),
            (51.0, '傍晚，就坐在池邊看夕陽。喜歡嗎？歡迎來看房！')): put(voice, say(text, 'Meijia', 185), at, 0.95)
    return duck(music + fx, voice.mean(1), 0.5) + voice


def beach():
    """Beach volleyball: a sunny plucked tune over a light beat, the surf, gulls, a pop at each touch, sand, the umpire's whistle, the commentator (the times follow RALLY, SL and POINTS in beach.js)."""
    music = np.zeros((N, 2)); fx = np.zeros((N, 2)); voice = np.zeros((N, 2)); beat = 60 / 116; bar = 4 * beat
    prog = [[60, 64, 67, 72], [57, 60, 64, 69], [53, 57, 60, 65], [55, 59, 62, 67]]; tune = [[76, 79, 81, 79, 76], [72, 76, 79, 76, 72], [77, 76, 72, 69, 72], [74, 79, 77, 74, 71]]      # C Am F G
    b = 0
    while b * bar < SECONDS - bar:
        at = b * bar; ch = prog[b % 4]; slow = 45.0 < at < 47.6
        if not slow:
            for k, (o, up) in enumerate(((0, 0), (1, 0), (1.5, 1), (2.5, 1), (3, 0), (3.5, 1))):                 # a strummed ukulele
                for j, m in enumerate(ch[::-1] if up else ch): put(music, pluck(m + 12, .28), at + o * beat + j * .012, 0.10, pan=.3)
            put(music, bass(ch[0] - 24, beat * .9), at, 0.30); put(music, bass(ch[0] - 24, beat * .4), at + 1.5 * beat, 0.22); put(music, bass(ch[0] - 17, beat * .9), at + 2.5 * beat, 0.22)
            for k in range(4):
                put(music, hat(), at + (k + .5) * beat, 0.14, pan=.25)
                if k % 2: put(music, snare(), at + k * beat, 0.16)
                else: put(music, kick(), at + k * beat, 0.34)
            if b % 8 >= 2:
                for k, m in enumerate(tune[b % 4]): put(music, celesta(m, .9), at + (0, .75, 1.5, 2.5, 3.25)[k] * beat, 0.20, pan=-.3)
        else: put(music, strings([m for m in ch[1:]], bar + .3), at, 0.25)
        b += 1
    put(music, strings([60, 64, 67, 72], 3.0), b * bar, 0.25)
    t = t_(N); swell = .35 + .65 * (.5 + .5 * np.sin(2 * np.pi * .11 * t)) ** 2; surf = low(rng.standard_normal(N), 900) * swell + band(rng.standard_normal(N), 1500, 6000) * .25 * swell ** 3; put(fx, surf, 0, 0.10, -.2)
    for at in (1.2, 5.5, 19.0, 35.4, 53.5):                                                                    # gulls
        for q in range(3):
            n = int(.28 * SR); u = t_(n) / .28; put(fx, (np.sin(2 * np.pi * np.cumsum(1500 - 500 * u + 120 * np.sin(u * 60)) / SR) + .4 * np.sin(4 * np.pi * np.cumsum(1500 - 500 * u) / SR)) * np.hanning(n), at + q * .36, 0.05, .5)
    def pop(hard):
        n = int(.16 * SR); u = t_(n); return np.sin(2 * np.pi * (170 + 160 * np.exp(-u * 50)) * u) * np.exp(-u * 30) + (.9 if hard else .25) * band(rng.standard_normal(n), 900, 5000) * np.exp(-u * (45 if hard else 90))
    def sand(d=.35): n = int(d * SR); return band(rng.standard_normal(n), 400, 3500) * np.exp(-t_(n) * 11)
    def vid(s): return s if s < 45.35 else 45.35 + (s - 45.35) / .3 if s < 46.25 else s + 2.1
    hard = (9, 12.75, 15.95, 22.5, 26.3, 29.6, 38.6, 46.0); soft = (10.35, 11.55, 13.4, 14.75, 23.85, 25.1, 26.95, 28.4, 30.25, 31.6, 32.8, 39.95, 41.15, 42.35, 43, 44.6)
    for s in hard: put(fx, pop(True), vid(s), 1.15 if s != 46.0 else 1.7)
    for s in soft: put(fx, pop(s == 42.35), vid(s), 0.7 if s != 42.35 else 1.1)
    for s in (16.5, 33.65, 46.55, 27.0, 43.0): put(fx, sand(), vid(s), 0.6); put(fx, thud(), vid(s), 0.25)
    put(fx, whoosh(2.0), 45.3, 0.9)
    for s, d in ((8.0, .5), (16.7, .6), (21.4, .5), (33.9, .6), (37.4, .5), (48.8, 1.1)):                     # the whistle
        n = int(d * SR); u = t_(n); put(fx, np.sin(2 * np.pi * 2900 * u + 3 * np.sin(2 * np.pi * 38 * u)) * env(n, .02, .06), s, 0.12)
    for s, d in ((16.8, 2.6), (33.9, 2.4), (48.8, 4.5)): put(fx, applause(d), s, 0.5)
    for at, text in ((2.0, '陽光、沙灘、排球！'), (17.6, '漂亮的扣球！一比零！'), (34.6, '輕輕一吊，得分！二比零！'), (43.3, '救到了！'), (49.6, '得分！比賽結束，三比零！')): put(voice, say(text, 'Meijia', 205), at, 0.95)
    return duck(music + fx, voice.mean(1), 0.55) + voice


def wrestle():
    """the wrestling ring (wrestle.js's E has the seconds): crowd, a rock beat, the mat, the count, the bell"""
    music = np.zeros((N, 2)); fx = np.zeros((N, 2)); voice = np.zeros((N, 2)); beat = 60 / 138; b = 0; roots = [40, 40, 43, 45]
    def mat(size):
        n = int(.5 * SR); t = t_(n); return (np.sin(2 * np.pi * (48 + 60 * np.exp(-t * 18)) * t) * np.exp(-t * 9) + .5 * band(rng.standard_normal(n), 150, 1800) * np.exp(-t * 22)) * size
    def bell():
        n = int(1.4 * SR); t = t_(n); return sum(a * np.sin(2 * np.pi * f * t) * np.exp(-t * d) for f, a, d in ((1180, 1, 3), (2370, .6, 5), (3140, .4, 7), (4210, .2, 10))) * .4
    while b * beat < 29:
        at = b * beat; count = 14.1 < at < 15.3 or 23.6 < at < 25.7                                       # the count: no music
        if not count:
            put(music, kick() if b % 2 == 0 else snare(), at, .5); put(music, hat(), at + beat / 2, .25, pan=.3)
            for h in (0, .5): put(music, np.tanh(4 * bass(roots[b // 8 % 4], beat * .45)), at + h * beat, .20); put(music, np.tanh(5 * bass(roots[b // 8 % 4] + 7, beat * .45)), at + h * beat, .10, pan=-.3)
        b += 1
    put(fx, crowd_bed(N, 1.0), 0, .55)
    for at, d in ((0, 2.2), (6.0, 2.0), (9.05, 1.8), (13.3, 1.6), (15.4, 1.6), (19.6, 2.2), (21.6, 1.6), (23.6, 1.6), (25.6, 4.2)): put(fx, cheer(d), at, .5)
    put(fx, applause(4.0), 25.8, .5)
    for at in (2.0, 25.75, 26.15, 26.55): put(fx, bell(), at, .55)
    for at, size in ((5.95, 1.3), (9.0, 1.6), (17.8, 1.1)): put(fx, whoosh(.16), at - .1, .4); put(fx, blow(size), at, .9)
    for at, size in ((6.42, .9), (9.9, .7), (13.3, 1.4), (19.6, 1.6), (23.57, 1.6)): put(fx, mat(size), at, .9)
    for at in (14.2, 14.9, 24.1, 24.8, 25.5): put(fx, mat(.7), at, .8)                                       # the referee's hand
    for at in (5.2, 22.75): put(fx, whoosh(.4), at, .6)
    for i in range(9): put(fx, thud(), 4.5 + i * .17, .22)                                                  # running
    for at, text in ((14.2, 'One!'), (14.9, 'Two!'), (24.1, 'One!'), (24.8, 'Two!'), (25.5, 'Three!')): put(voice, say(text, 'Samantha', 200), at, .9)
    for at, text in ((.2, '女子摔角冠軍賽！'), (9.2, '飛身雙腳踢！'), (19.0, '後翻摔！'), (26.4, '新的冠軍，露娜！')): put(voice, say(text, 'Meijia', 220), at, .85)
    return duck(music * .8 + fx, voice.mean(1), .45) + voice


def cut(x, which):
    """The pieces the video keeps (cuts.json, seconds), joined with a short crossfade; a sound that is not listed there stays whole"""
    import json
    segs = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cuts.json'))).get(which)
    if not segs:
        return x
    half = int({'yoga': .2, 'house': .12}.get(which, .03) * SR); out = np.zeros((round(sum(b - a for a, b in segs) * SR) + 2 * half, 2)); at = half
    for a, b in segs:                                                                              # each piece a little longer at both ends, so that the sum of two never dips
        i0, n = int(a * SR) - half, int((b - a) * SR) + 2 * half; k = np.clip(np.arange(i0, i0 + n), 0, len(x) - 1); y = x[k].copy()
        w = np.sin(np.linspace(0, np.pi / 2, 2 * half))[:, None]; y[:2 * half] *= w; y[-2 * half:] *= w[::-1]
        p = at - half; y = y[:len(out) - p]; out[p:p + len(y)] += y; at += n - 2 * half
    return out[half:-half]


if __name__ == '__main__':
    which, out = sys.argv[1], sys.argv[2]
    x = {'yoga': yoga, 'athlete': athlete, 'fighter': fighter, 'ice': ice, 'archer': archer, 'house': house, 'beach': beach, 'ktv': ktv, 'wrestle': wrestle}[which]()
    x = cut(x, which)
    fade = int(0.4 * SR); x[:fade] *= np.linspace(0, 1, fade)[:, None]; x[-fade:] *= np.linspace(1, 0, fade)[:, None]
    x = np.tanh(x / (np.percentile(np.abs(x), 99.9) + 1e-9) * 1.1) * {'yoga': 0.6, 'athlete': 0.85, 'fighter': 0.85, 'ice': 0.8, 'archer': 0.85, 'house': 0.8, 'beach': 0.85, 'ktv': 0.85, 'wrestle': 0.85}[which]   # level, with a soft ceiling; the yoga room is quieter
    f = wave.open(out, 'w'); f.setnchannels(2); f.setsampwidth(2); f.setframerate(SR); f.writeframes((x * 32767).astype(np.int16).tobytes()); f.close()
    print(out, 'seconds', len(x) / SR, 'peak %.2f' % np.abs(x).max(), 'rms %.3f' % np.sqrt((x ** 2).mean()))
