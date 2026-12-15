# /// script
# requires-python = ">=3.10,<3.13"
# dependencies = ["kokoro==0.9.4", "soundfile", "numpy", "pip"]
# ///
"""Generate one WAV and a word/phrase timing file per recording chapter."""
import json, os, re, math, hashlib, subprocess
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS","4")
os.chdir(Path(__file__).parent)
import numpy as np
import soundfile as sf
from kokoro import KPipeline

SR=24000
SPEED=1.03
VOICE="am_michael.pt"
CACHE=Path(".cache")
CACHE.mkdir(exist_ok=True)
pipeline=None

def require_voice():
    """Pin the male voice embedding and verify it before loading."""
    model = Path(VOICE)
    voice_hash = "9a443b79a4b22489a5b0ab7c651a0bcd1a30bef675c28333f06971abbd47bd37"
    if not model.exists():
        url = "https://huggingface.co/hexgrad/Kokoro-82M/resolve/main/voices/" + VOICE
        subprocess.run(["curl", "-fLsS", url, "-o", VOICE], check=True)
    if hashlib.sha256(model.read_bytes()).hexdigest() != voice_hash:
        raise ValueError(f"{model} does not match the voice used for ProVision.")

phones={
    "ProVision":"pɹOvˈɪʒən", "Davao":"dɑvˈW", "Butuan":"bʊtuˈɑn",
    "Tagum":"tˈɑɡʊm", "Mindanao":"mɪndənˈW", "Cagayan":"kɑɡɑjˈɑn",
    "de Oro":"dɛ ˈɔɾo", "Valencia":"vɑlˈɛnsjɑ", "Dijkstra's":"dˈIkstɹəz",
    "Kruskal's":"kɹˈʌskəlz", "Streamlit":"stɹˈimlɪt",
    "General Santos":"dʒˈɛnəɹəl sˈɑntos", "Folium":"fˈOliəm",
    "MapLibre":"mˈæplˌibɹe", "Surigao":"suɾɪɡˈW",
}
def present(s):
    pairs={
        "two point zero":"2.0", "three D":"3D", "two D":"2D",
        "C S V":"CSV", "deck G L":"deck.gl", "twenty tons":"20 tons",
        "ten-wheeler":"10-wheeler", "six-wheeler":"6-wheeler",
        "three hundred kilometers":"300 kilometers",
        "four hundred and sixty-five kilometers":"465 kilometers",
        "twenty-two thousand, eight hundred and eighty-six pesos":"₱22,886",
        "fifteen thousand, two hundred pesos":"₱15,200",
        "fifty-five percent":"55%", "bucket eight":"bucket 8",
        "one hundred thousand pesos":"₱100,000",
    }
    for source,target in pairs.items():
        s=s.replace(source,target)
    return s
def speak(text):
    global pipeline
    for word,ph in phones.items():
        text=re.sub(r"\b"+re.escape(word)+r"\b",f"[{word}](/{ph}/)",text)
    key=hashlib.sha256(f"{text}_{VOICE}_{SPEED}".encode()).hexdigest()
    path=CACHE/key
    if not path.with_suffix(".json").exists():
        if pipeline is None:
            pipeline=KPipeline(lang_code="a",repo_id="hexgrad/Kokoro-82M",device="cpu")
        generated=list(pipeline(text,voice=VOICE,speed=SPEED))
        assert len(generated)==1, text
        r=generated[0]
        print(text,r.phonemes,flush=True)
        tokens=[dict(word=t.text,start=t.start_ts,end=t.end_ts) for t in r.tokens if t.start_ts is not None and t.end_ts is not None and any(c.isalnum() for c in t.text)]
        np.save(path,r.audio.cpu().numpy())
        path.with_suffix(".json").write_text(json.dumps(tokens,ensure_ascii=False))
    return np.load(path.with_suffix(".npy")),json.loads(path.with_suffix(".json").read_text())

def norm(t):
    return ''.join(c.lower() for c in t if c.isalnum())
def make_scene(chapter):
    header,*lines=chapter.splitlines()
    _,scene,target,title=header.split(" ",3)
    events=[]
    for line in lines:
        goal,body=line.split(" ",1)
        parts=body.split(" | ")
        a,words=speak(" ".join(parts))
        assert norm(" ".join(parts))==norm(" ".join(w["word"] for w in words)), (body,words)
        phrases=[]
        i=0
        for part in parts:
            j=i
            while i<len(words) and len(norm("".join(w["word"] for w in words[j:i])))<len(norm(part)):
                i+=1
            phrases.append(dict(start=words[j]["start"],end=words[i-1]["end"],text=present(part)))
        # Trim only leading/trailing silence. Preserve consonant tails and model cadence.
        nz=np.flatnonzero(np.abs(a)>0.003)
        lo=max(0,min(nz[0]-1200,round((words[0]['start']-.08)*SR)))
        hi=min(len(a),max(nz[-1]+1600,round((words[-1]['end']+.10)*SR)))
        events.append((float(goal),a[lo:hi],words,phrases,lo))
    # Fit the requested pace without overlap. Borrow free time from earlier holds.
    starts=[]; cursor=.35
    for goal,a,*_ in events:
        start=max(cursor,goal)
        starts.append(start)
        cursor=start+len(a)/SR+.19
    end=float(target)-(9 if scene=="15" else .4)
    latest=end
    for i in reversed(range(len(events))):
        latest=min(starts[i],latest-len(events[i][1])/SR)
        starts[i]=latest
        latest-=.19
    shift=max(0,.26-starts[0])
    starts=[s+shift for s in starts]
    duration=max(int(target),math.ceil(starts[-1]+len(events[-1][1])/SR+.35+(9 if scene=="15" else 0)))
    audio=np.zeros(duration*SR,dtype=np.float32)
    captions=[]; timing=[]
    for start,(_,a,words,phrases,lo) in zip(starts,events):
        s=round(start*SR)
        audio[s:s+len(a)]=a
        for tok in words+phrases:
            for col in ("start","end"):
                tok[col]=round(tok[col]+(s-lo)/SR,3)
        timing.extend(words)
        captions.extend(phrases)
    for i,cap in enumerate(captions):
        nxt=captions[i+1]["start"] if i+1<len(captions) else duration
        cap["end"]=round(min(nxt,max(cap["end"]+.19,cap["start"]+1.05)),3)
        assert cap["start"]<cap["end"]
    sf.write(CACHE/(scene+".wav"),audio,SR,subtype="FLOAT")
    subprocess.run(["ffmpeg","-loglevel","error","-y","-i",str(CACHE/(scene+".wav")),"-af","loudnorm=I=-16:TP=-1.5:LRA=11","-ar",str(SR),scene+".wav"],check=True)
    data=dict(id=int(scene),title=title,duration=duration,captions=captions,words=timing)
    Path(scene+".json").write_text(json.dumps(data,ensure_ascii=False,indent=2))
    print(scene,duration,starts,flush=True)
    return data

def srt_time(t):
    total=round(t*1000)
    minutes,ms=divmod(total,60000)
    return f"{minutes//60:02}:{minutes%60:02}:{ms//1000:02},{ms%1000:03}"

def assemble(scenes):
    all_audio=[]; subs=[]; cursor=0; rows=[]; transcript=[]
    for scene in scenes:
        audio,sr=sf.read(f"{scene['id']:02}.wav")
        assert sr==SR and len(audio)==scene["duration"]*SR
        all_audio.append(audio)
        rows.append({**scene,"start":cursor})
        transcript.extend([f"## {srt_time(cursor)[3:8]}  {scene['title']}",""," ".join(c["text"] for c in scene["captions"]),""])
        for cue in scene["captions"]:
            times=f"{srt_time(cursor+cue['start'])} --> {srt_time(cursor+cue['end'])}"
            subs.append(f"{len(subs)+1}\n{times}\n{cue['text']}\n")
        cursor+=scene["duration"]
    sf.write("voiceover.wav",np.concatenate(all_audio),SR)
    Path("captions.srt").write_text("\n".join(subs))
    Path("scenes.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2))
    Path("transcript.md").write_text("# ProVision 2.0 · Narration\n\n"+"\n".join(transcript))
    print(len(subs),"subtitle cues,",cursor,"seconds")
if __name__=="__main__":
    require_voice()
    scenes=[make_scene(chapter) for chapter in Path("script.txt").read_text().strip().split("\n\n")]
    assemble(scenes)
