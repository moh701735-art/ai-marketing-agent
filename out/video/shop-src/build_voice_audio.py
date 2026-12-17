import numpy as np, subprocess, wave, json
SP=[(0.77,2.25),(2.4,4.5),(4.64,6.85),(7.28,9.05),(9.12,11.55),(11.72,15.18),(15.72,17.22),(17.31,18.78),(18.97,20.8),(20.98,22.62),(23.45,26.0),(26.43,29.16),(29.5,32.05)]
O=[3,3,3.5,3.5,3.5,3.5,3.5,3.5,3.5,3.5,3.5,3.5,5.0]
SR=48000
subprocess.run("ffmpeg -y -loglevel error -i /root/.claude/uploads/e21e50ec-3ef0-5cc6-b414-636fc6a467f2/fdbf6c8c-332-187_2.m4a -ar 48000 -ac 1 v48.wav",shell=True,check=True)
def rd(p):
    w=wave.open(p); return np.frombuffer(w.readframes(w.getnframes()),dtype=np.int16).astype(np.float32)/32768
src=rd("v48.wav")
segs=[];starts=[];t=0.45;ks=[]
for i,(s,e) in enumerate(SP):
    nat=e-s
    k=min(1.25,max(1.1,(O[i]/1.35-0.3)/nat)); ks.append(round(k,2))
    a=src[int((s-.03)*SR):int((e+.03)*SR)]
    np.save("seg_in.npy",a)
    w=wave.open("seg_in.wav","wb");w.setnchannels(1);w.setsampwidth(2);w.setframerate(SR);w.writeframes((a*32767).astype(np.int16).tobytes());w.close()
    subprocess.run(f"ffmpeg -y -loglevel error -i seg_in.wav -af atempo={1/k:.4f},afade=t=in:d=0.02,afade=t=out:d=0.03:st=0 seg_out.wav",shell=True,check=True) if False else subprocess.run(f"ffmpeg -y -loglevel error -i seg_in.wav -af atempo={1/k:.4f} seg_out.wav",shell=True,check=True)
    b=rd("seg_out.wav"); n=min(len(b),int(0.02*SR)); b[:n]*=np.linspace(0,1,n); b[-n:]*=np.linspace(1,0,n)
    segs.append(b); starts.append(t+0.03*k)   # speech start (after 30ms lead)
    t+=len(b)/SR+0.30
end=t+0.3
out=np.zeros(int(end*SR)+1,dtype=np.float32); tt=0.45
for b in segs:
    o=int(tt*SR); out[o:o+len(b)]+=b; tt+=len(b)/SR+0.30
w=wave.open("voice_sync.wav","wb");w.setnchannels(1);w.setsampwidth(2);w.setframerate(SR);w.writeframes((np.clip(out,-1,1)*32767).astype(np.int16).tobytes());w.close()
json.dump({"starts":starts,"end":end,"k":ks},open("timing.json","w"))
print(ks, [round(x,2) for x in starts], round(end,2))
