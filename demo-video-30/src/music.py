"""Generate an original instrumental bed from a deterministic note score."""
import json, math, wave
from pathlib import Path
import numpy as np
scenes=json.loads(Path('voice/scenes.json').read_text())
duration=sum(s['duration'] for s in scenes)
sr=24000
beat=60/96
mix=np.zeros((round(duration*sr),2),np.float32)
rng=np.random.default_rng(122)
chords=[
 (38,57,61,64,66),(45,56,59,61,64),(42,57,61,64,68),(40,56,59,62,66),
 (35,54,57,61,64),(38,57,61,64,69),(45,56,61,64,71),(40,57,59,64,66)]
def play(start,note,kind,vol,pan=.5):
    delay=int(start*sr)
    if delay>=len(mix):return
    section=mix[delay:delay+int(sr*dict(pad=4.2,bass=2.6,keys=2.1,kick=.28,tick=.09)[kind])]
    t=np.arange(len(section))/sr
    phase=t*math.tau*440*2**((note-69)/12)
    if kind=='pad':
        signal=(np.sin(phase)+np.sin(phase*1.002))*.5*(1-np.exp(-t*3))*np.minimum(1,(4.2-t)/1.9)**2
    elif kind=='keys':
        signal=(np.sin(phase+.8*np.sin(phase*2)*np.exp(-8*t))+.12*np.sin(phase*3.004))*np.exp(-3*t)*(1-np.exp(-120*t))
    elif kind=='bass':
        signal=(np.sin(phase)+.22*np.sin(phase*2))*np.exp(-1.45*t)*(1-np.exp(-20*t))
    elif kind=='kick':
        signal=np.sin(2*np.pi*(50*t-2.8*np.exp(-34*t)))*np.exp(-19*t)
    else:
        signal=np.diff(rng.normal(0,1,len(t)+1))*np.exp(-72*t)
    section[:,0]+=signal*vol*(1-pan)**.5
    section[:,1]+=signal*vol*pan**.5
for bar in range(math.ceil(duration/(beat*4))):
    at=bar*beat*4
    if at>duration-5:break
    c=chords[bar%8] if at<duration-8 else chords[1]
    lift=at<18 or scenes[9]['start']+15<at<scenes[10]['start'] or at>duration-22
    for j,n in enumerate(c[1:]):play(at+.035*j,n,'pad',.116,.2+.2*j)
    play(at,c[0],'bass',.29)
    if at>duration-8:continue
    if bar%8 not in (3,7) or lift:
        for k in ([0,2.5] if bar%2==0 else [0,3]):
            play(at+k*beat,0,'kick',.29)
        for k in [.5,1.5,2.5,3.5]:play(at+k*beat,0,'tick',.026,.35 if k<2 else .65)
    notes=[[1,3,4,2],[3,2,1,3],[2,4,3,1],[4,2,1,2]][bar%4]
    for j,k in enumerate([.5,1.5,2,3.5]):
        if lift or (j+bar)%3==0:
            play(at+k*beat,c[notes[j]]+(12 if bar%8 in (0,2) else 0),'keys',.15,.32+.12*j)
mix[:sr]*=np.linspace(0,1,sr)[:,None]
mix[-sr*5:]*=np.linspace(1,0,sr*5)[:,None]
mix*=.85/np.max(np.abs(mix))
with wave.open('out/music.wav','wb') as w:
    w.setparams((2,2,sr,0,'NONE','NONE'))
    w.writeframes((mix*32767).astype('<i2').tobytes())
