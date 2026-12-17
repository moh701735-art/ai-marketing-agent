import numpy as np, subprocess, wave, json
SP=[(0.77,2.25),(2.4,4.5),(4.64,6.85),(7.28,9.05),(9.12,11.55),(11.72,15.18),(15.72,17.22),(17.31,18.78),(18.97,20.8),(20.98,22.62),(23.45,26.0),(26.43,29.16),(29.5,32.05)]
SR=48000; TEMPO=1.10; GAP=0.18; LEAD=0.45
def rd(p):
    w=wave.open(p); return np.frombuffer(w.readframes(w.getnframes()),dtype=np.int16).astype(np.float32)/32768
def wr(p,a):
    w=wave.open(p,"wb");w.setnchannels(1);w.setsampwidth(2);w.setframerate(SR);w.writeframes((np.clip(a,-1,1)*32767).astype(np.int16).tobytes());w.close()
src=rd("v48.wav"); segs=[]
FILT=(f"highpass=f=90,afftdn=nf=-28,adeclick=w=55:o=75:t=2,"
      f"silenceremove=stop_periods=-1:stop_duration=0.12:stop_threshold=-38dB:stop_silence=0.05,"
      f"atempo={TEMPO},equalizer=f=3200:t=q:w=1:g=2.5,equalizer=f=200:t=q:w=1:g=-1.5,"
      f"acompressor=threshold=-22dB:ratio=3:attack=5:release=60:makeup=4")
for i,(s,e) in enumerate(SP):
    wr("seg_in.wav",src[int((s-.02)*SR):int((e+.04)*SR)])
    subprocess.run(f'ffmpeg -y -loglevel error -i seg_in.wav -af "{FILT}" seg_out.wav',shell=True,check=True)
    b=rd("seg_out.wav")
    # trim leading/trailing near-silence
    m=np.abs(b)>0.01; idx=np.where(m)[0]; b=b[idx[0]:idx[-1]+int(0.05*SR)]
    n=int(0.006*SR); b[:n]*=np.linspace(0,1,n); b[-n:]*=np.linspace(1,0,n)
    segs.append(b)
starts=[];t=LEAD
for b in segs: starts.append(t); t+=len(b)/SR+GAP
end=t+0.25
out=np.zeros(int(end*SR)+1,dtype=np.float32)
for st,b in zip(starts,segs): o=int(st*SR); out[o:o+len(b)]+=b
wr("voice_sync.wav",out)
json.dump({"starts":starts,"end":end},open("timing.json","w"))
json.dump([round(len(b)/SR,2) for b in segs],open("durs.json","w"))
print([round(len(b)/SR,2) for b in segs],[round(x,2) for x in starts],round(end,2))
