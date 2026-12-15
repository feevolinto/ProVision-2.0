"""Check narration, per-scene timecodes and sidecar subtitle consistency."""
import json
from pathlib import Path
import wave

def tc(t):
    m,s=divmod(round(t*1000),60000)
    return f"{m//60:02}:{m%60:02}:{s//1000:02},{s%1000:03}"

def read_audio(path,seconds):
    with wave.open(str(path)) as wav:
        assert wav.getframerate()==24000 and wav.getnchannels()==1
        assert wav.getsampwidth()==2 and wav.getnframes()==round(24000*seconds)
        return wav.readframes(wav.getnframes())

def main():
    root=Path(__file__).parent
    scenes=json.loads((root/"scenes.json").read_text())
    assert len(scenes)==15
    blocks=(root/"captions.srt").read_text().strip().split("\n\n")
    audio=[]
    pos=idx=word_count=0
    for i,scene in enumerate(scenes,1):
        assert i==scene["id"] and pos==scene["start"]
        assert all(scene[k]==v for k,v in json.loads((root/f"{i:02}.json").read_text()).items())
        duration=scene["duration"]
        audio.append(read_audio(root/f"{i:02}.wav",duration))
        prev=0
        for cue in scene["captions"]:
            a,b=cue["start"],cue["end"]
            assert prev<=a<b<=duration
            assert len(cue["text"])<=80
            assert blocks[idx]==f"{idx+1}\n{tc(pos+a)} --> {tc(pos+b)}\n{cue['text']}"
            prev=b
            idx+=1
        for word in scene["words"]:
            assert 0<=word["start"]<=word["end"]<=duration
            assert any(c["start"]<=word["start"]<c["end"] for c in scene["captions"]),word
            word_count+=1
        pos=round((pos+duration)*30)/30
    assert duration-prev>=7 and idx==len(blocks)
    assert read_audio(root/"voiceover.wav",pos)==b"".join(audio)
    print(f"Verified {len(scenes)} scenes, {word_count} timed tokens, {idx} subtitles, {pos} seconds.")

if __name__=="__main__":
    main()
