#!/usr/bin/env python3
"""Build the explainer video track from the OWNER's free-form voice recording (not the 22-line script).

usage: build_owner_voice.py rec.(m4a|wav) OUTDIR
The recording was transcribed (Whisper) and the clean parts chosen by hand below: stutters, fillers (اه/يعني),
repeated phrases and the trailing hesitation are dropped. Each clip edge is snapped to the quietest spot nearby
and cross-faded, silence between clips is the recording's own room tone.
Writes OUTDIR/voice.wav, OUTDIR/timeline2.json (real->old scene time map) and OUTDIR/caps2.json (captions in real time).
"""
import array, json, math, os, subprocess, sys, wave

SR = 44100
PAD = 0.35          # pause between clips inside a scene
SCENE_GAP = 0.55    # pause where the scene changes
OUTRO = 3.6         # silence at the end with the link card

# scene index -> old (animation) time range, from index.html SC
SC = [(0, 6), (6, 12), (12, 19), (19, 29.5), (29.5, 35.5), (35.5, 42.5), (42.5, 50), (50, 56)]

# (scene, rec_start, rec_end, [(rec_from, rec_to, text, highlight word indexes)])
CLIPS = [
 (0, 11.30, 16.90, [(11.40, 12.90, "تشتغل إعلانات؟", []), (12.90, 14.90, "وتضيّع وقتك بين أربع منصات", [3, 4]), (14.90, 16.90, "تيك توك… فيسبوك… إنستغرام… سناب شات", [])]),
 (1, 17.35, 22.89, [(17.40, 19.80, "منصّة وحدة تجمعهم كلهم", [0, 1]), (19.85, 22.80, "تربط بضغطة زر واحدة", [1, 2, 3])]),
 (2, 22.80, 26.75, [(22.80, 24.95, "وترفع حملاتك بمكان واحد", [2, 3]), (24.95, 26.75, "تيك توك… فيسبوك… إنستغرام… سناب شات", [])]),
 (3, 26.70, 30.40, [(26.70, 28.70, "والحل؟ موظّف ذكي", [1, 2]), (28.70, 29.80, "يدير حملاتك", [1]), (29.80, 30.40, "وأنت ما لك دخل", [])]),
 (3, 31.38, 35.20, [(31.45, 33.60, "مجرد تقول له: ارفع الحملة", [3, 4]), (33.70, 35.20, "نزّل الحملة", [0, 1])]),
 (3, 35.25, 38.10, [(35.25, 36.70, "ويتابع حملاتك بعدك", [0]), (36.70, 38.10, "وإذا سعر الحملة غالي…", [3, 4])]),
 (4, 38.25, 41.13, [(38.30, 39.90, "وإذا الحملة زينة", []), (40.00, 41.13, "يكلك: كرّرها كرّرها!", [1, 2])]),
 (4, 41.60, 45.75, [(41.60, 44.45, "ويعرّفك الحملات الناجحة", [2, 3]), (44.50, 45.75, "من الفاشلة", [1])]),
 (5, 47.30, 51.80, [(47.40, 49.80, "والأقوى؟ صفحات هبوط", [1, 2, 3]), (49.85, 51.80, "سوّي صفحات هبوط عالمية", [1, 2, 3])]),
 (5, 57.30, 60.40, [(57.38, 58.30, "تضيف بيها صور", [2]), (58.30, 60.40, "وكل شي تريده", [1, 2])]),
 (5, 60.74, 64.10, [(60.80, 64.10, "وتقدر تطلع منها طلبات هواية", [3, 4])]),
 (5, 72.15, 74.00, [(72.20, 74.00, "والطلبات تجيك جاهزة", [0, 2])]),
 (6, 89.50, 102.40, [(89.80, 92.95, "عندك محل أو كوفي أو متجر؟", [1, 3, 5]), (93.00, 97.20, "تسوي منيو خاص بالباركود", [1, 3]),
                     (97.25, 98.20, "وتعطيه للعملاء", []), (98.25, 100.80, "منيو كامل مجهز", [0]), (100.85, 102.40, "كله بمكان واحد", [1, 2])]),
 (7, 106.00, 110.03, [(106.05, 108.30, "كل شي تحتاجه داخل الموقع", [0, 1]), (108.35, 110.03, "تقدر تراسل الدعم", [2, 3])]),
]
OUTRO_CAPS = [(0.0, 1.7, "سجّل الحين وجرّب", [0, 1]), (1.7, OUTRO, "app.mohammedai.tech", [0])]


def run(*a):
    r = subprocess.run(a, capture_output=True, text=True)
    if r.returncode: raise SystemExit(r.stderr[-600:])
    return r


def load(path):
    tmp = os.path.join(os.path.dirname(os.path.abspath(path)), "_owner44.wav")
    run("ffmpeg", "-v", "error", "-y", "-i", path, "-ac", "1", "-ar", str(SR), tmp)
    w = wave.open(tmp); n = w.getnframes(); raw = w.readframes(n); w.close()
    return array.array("h", raw)


def envelope(d, win=0.010):
    k = int(SR * win); env = []
    for i in range(0, len(d) - k, k):
        s = 0
        for x in d[i:i + k]: s += x * x
        env.append(20 * math.log10(math.sqrt(s / k) / 32768 + 1e-9))
    return env


def valley(env, t, r):
    a = max(1, int((t - r) / 0.010)); b = min(len(env) - 2, int((t + r) / 0.010))
    best = min(range(a, b), key=lambda i: sum(env[i - 1:i + 2]) / 3)
    return best * 0.010 + 0.005, sum(env[best - 1:best + 2]) / 3


def fade(buf, n_in, n_out):
    L = len(buf)
    for i in range(min(n_in, L)): buf[i] = int(buf[i] * i / n_in)
    for i in range(min(n_out, L)): buf[L - 1 - i] = int(buf[L - 1 - i] * i / n_out)
    return buf


def main():
    if len(sys.argv) < 3: sys.exit(__doc__)
    rec, out = sys.argv[1], sys.argv[2]; os.makedirs(out, exist_ok=True)
    d = load(rec); env = envelope(d)
    tone = d[int(3.4 * SR):int(5.8 * SR)]          # the recording's own room tone (quiet part before speech)
    report = []
    clips = []
    for sc, a, b, caps in CLIPS:
        a2, da = valley(env, a, 0.12); b2, db = valley(env, b, 0.12)
        report.append((sc, round(a, 2), round(a2, 2), round(da), round(b, 2), round(b2, 2), round(db)))
        clips.append((sc, a2, b2, caps))
    print("edge report (scene, want_start, cut_start, dB, want_end, cut_end, dB):")
    for r in report: print("  ", r)

    pcm = array.array("h"); t = 0.0; map_pieces = []; caps_out = []
    def pad(sec):
        n = int(sec * SR); buf = array.array("h", (tone[i % len(tone)] for i in range(n)))
        return fade(buf, int(0.03 * SR), int(0.03 * SR))
    pcm.extend(pad(0.25)); t = 0.25
    scene_start_real = {}; scene_end_real = {}
    prev_sc = None
    for idx, (sc, a, b, caps) in enumerate(clips):
        if prev_sc is not None:
            g = SCENE_GAP if sc != prev_sc else PAD
            pcm.extend(pad(g)); t += g
            if sc != prev_sc: scene_end_real[prev_sc] = t - g / 2; scene_start_real[sc] = t - g / 2
        if sc not in scene_start_real: scene_start_real[sc] = 0.0
        seg = array.array("h", d[int(a * SR):int(b * SR)]); fade(seg, int(0.025 * SR), int(0.04 * SR))
        off = t
        for (f0, f1, text, hl) in caps:
            caps_out.append([round(off + (max(f0, a) - a), 3), round(off + (min(f1, b) - a), 3), text, hl])
        pcm.extend(seg); t += len(seg) / SR; prev_sc = sc
    # outro: link card
    pcm.extend(pad(0.4)); t += 0.4
    scene_end_real[prev_sc] = t - 0.2; scene_start_real[7] = scene_start_real.get(7, t)
    o0 = t
    # last speech scene (7) keeps going through the outro, caption of the outro
    pcm.extend(pad(OUTRO)); t += OUTRO
    for f0, f1, text, hl in OUTRO_CAPS: caps_out.append([round(o0 + f0, 3), round(o0 + f1, 3), text, hl])
    scene_end_real[7] = t
    total = t + 0.3
    pcm.extend(pad(0.3))
    # map: one linear piece per scene (real -> old)
    scs = sorted(scene_start_real)
    scene_start_real[scs[0]] = 0.0
    for i, sc in enumerate(scs):
        rs = scene_start_real[sc]; re_ = scene_end_real[sc] if sc in scene_end_real else total
        if i + 1 < len(scs): re_ = scene_start_real[scs[i + 1]]
        else: re_ = total
        old_a, old_b = SC[sc]; R = re_ - rs; N = old_b - old_a
        if N / R >= 0.75:                                   # one linear piece (animation follows the speech)
            map_pieces.append([round(rs, 3), round(R, 3), old_a, N])
        else:                                               # speech much longer than the scene: play at 0.75x, hold the finished scene, then fade out
            A = (N - 0.28) / 0.75
            map_pieces.append([round(rs, 3), round(A, 3), old_a, round(N - 0.28, 3)])
            map_pieces.append([round(rs + A, 3), round(R - A - 0.3, 3), round(old_b - 0.28, 3), 0])
            map_pieces.append([round(re_ - 0.3, 3), 0.3, round(old_b - 0.28, 3), 0.28])
    print("scene real spans / old len / speed ratio (old per real):")
    for m in map_pieces: print("  ", m, "ratio=%.2f" % (m[3] / m[1] if m[1] else 0))
    raw = os.path.join(out, "voice_raw.wav")
    w = wave.open(raw, "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes()); w.close()
    run("ffmpeg", "-v", "error", "-y", "-i", raw, "-af",
        "highpass=f=70,afftdn=nr=10:nf=-35,acompressor=threshold=-24dB:ratio=2.5:attack=8:release=120,loudnorm=I=-16:TP=-1.5:LRA=9",
        "-ar", "44100", "-ac", "2", os.path.join(out, "voice.wav"))
    json.dump({"total": round(total, 2), "map": map_pieces}, open(os.path.join(out, "timeline2.json"), "w"))
    json.dump(caps_out, open(os.path.join(out, "caps2.json"), "w"), ensure_ascii=False)
    print("OK total=%.2fs clips=%d captions=%d" % (total, len(clips), len(caps_out)))


main()
