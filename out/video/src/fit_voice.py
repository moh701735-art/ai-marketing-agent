#!/usr/bin/env python3
"""Fit a HUMAN voice recording to the explainer video.

usage: fit_voice.py recording.(m4a|mp3|wav|ogg) [--lines 22] [--out DIR]
The speaker reads the 22 lines of voiceover-iraqi.txt in order, pausing ~1 second between lines.
The script splits the recording on those pauses, trims each line, writes DIR/timeline.json
(used by shoot.js) and DIR/voice.wav (mixed track aligned to the new timeline).
Exit code 2 = could not find exactly N lines (read the printed pause report, re-record or pass --lines).
"""
import json, os, re, subprocess, sys, tempfile

def run(*a):
    return subprocess.run(a, capture_output=True, text=True)

def dur(f):
    return float(run('ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',f).stdout)

def segments(src, noise, d):
    r = run('ffmpeg','-hide_banner','-i',src,'-af',f'silencedetect=noise={noise}dB:d={d}','-f','null','-')
    starts = [float(x) for x in re.findall(r'silence_start: ([\d.]+)', r.stderr)]
    ends = [float(x) for x in re.findall(r'silence_end: ([\d.]+)', r.stderr)]
    total = dur(src)
    segs, cur = [], 0.0
    for s, e in zip(starts, ends):
        if s - cur > 0.25: segs.append((cur, s))
        cur = e
    if total - cur > 0.25: segs.append((cur, total))
    return segs

def main():
    args = sys.argv[1:]
    if not args: sys.exit(__doc__)
    src = args[0]; n = 22; out = '.'
    if '--lines' in args: n = int(args[args.index('--lines')+1])
    if '--out' in args: out = args[args.index('--out')+1]
    os.makedirs(out, exist_ok=True)
    best = None
    for noise in (-35, -40, -30, -45, -28):
        for d in (0.7, 0.6, 0.5, 0.45, 0.4, 0.35, 0.3):
            sg = segments(src, noise, d)
            if len(sg) == n: best = sg; break
        if best: break
    if not best:
        sg = segments(src, -35, 0.5)
        print(f'FAILED: found {len(sg)} segments, expected {n}.', file=sys.stderr)
        for i, (a, b) in enumerate(sg): print(f'  {i+1}: {a:.2f}-{b:.2f}s', file=sys.stderr)
        sys.exit(2)
    old = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'capwin.json')))
    assert len(old) == n, 'capwin.json must have one window per line'
    clips = []
    for i, (a, b) in enumerate(best):
        f = os.path.join(out, f'c{i}.wav')
        run('ffmpeg','-v','error','-y','-ss',str(max(0, a-0.04)),'-to',str(b+0.06),'-i',src,'-ac','1','-ar','44100','-af','afade=t=in:d=0.02,afade=t=out:d=0.05',f)
        clips.append(f)
    aud = [dur(f) for f in clips]
    scene_end = {2,5,8,11,13,15,18,21}
    m, t = [], 0.2
    for i, (a, b) in enumerate(old):
        nd = max(aud[i] + 0.3, (b - a) * 0.72)
        if i in scene_end: nd += 0.2
        if i == n - 1: nd += 0.9
        m.append([round(t,3), round(nd,3), a, b - a, round(t + 0.03, 3)])
        t += nd
    tot = round(t + 0.3, 2)
    json.dump({'total': tot, 'map': m}, open(os.path.join(out, 'timeline.json'), 'w'))
    ins, fl = [], []
    for i, r in enumerate(m):
        ins += ['-i', clips[i]]
        ms = int(r[4] * 1000)
        fl.append(f'[{i}:a]adelay={ms}|{ms}[a{i}]')
    fl.append(''.join(f'[a{i}]' for i in range(n)) + f'amix=inputs={n}:normalize=0,alimiter=limit=0.95,apad=whole_dur={tot}[o]')
    run('ffmpeg','-v','error','-y',*ins,'-filter_complex',';'.join(fl),'-map','[o]','-t',str(tot),'-ar','44100','-ac','2',os.path.join(out,'voice.wav'))
    print(f'OK total={tot}s lines={n} -> {out}/timeline.json, {out}/voice.wav')

main()
