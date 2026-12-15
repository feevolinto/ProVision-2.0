"""Assemble real browser recordings, Remotion inserts and chapter captions."""
import numpy as np
import json,subprocess as sp,sys,shutil,textwrap
from pathlib import Path
from functools import partial
run=partial(sp.run,check=True)
out=Path('out')
out.mkdir(exist_ok=True)
titles=['ProVision 2.0','The order','Graph model','Find a hub','3D view','Delivery setup','Dijkstra','Order costs','Compare options','Rate tables','Via a depot','Kruskal','Hash table','Data & exports','ProVision 2.0']
cards={3:('Graph',24),7:('Heap',23.75),12:('Union',21),13:('Chain',24)}
def clock(t):
    t=round(t*100)
    return f'{t//360000}:{t//6000%60:02}:{t//100%60:02}.{t%100:02}'
def track(scene):
    i=scene['id']
    dur=scene['duration']
    tag=f'{i:02}'
    ass=out/(tag+'.ass')
    lines=['''[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 2
ScaledBorderAndShadow: yes
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Text,IBM Plex Sans,49,&H00F3FBFA,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,5,0,0,0,1
Style: Label,IBM Plex Sans,34,&H00D0E8BD,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,0,0,4,0,0,0,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text''']
    def event(a,b,style,s):lines.append(f'Dialogue: 0,{clock(a)},{clock(b)},{style},,0,0,0,,{s}')
    event(0,dur,'Label',r'{\pos(44,1020)\c&H86BAFF&}'+tag)
    event(0,dur,'Label',r'{\pos(108,1020)}'+titles[i-1])
    for c in scene['captions']:
        rows=textwrap.wrap(c['text'],width=63,break_on_hyphens=False)
        if len(rows)>1:rows=textwrap.wrap(c['text'],width=max(38,len(c['text'])//2+6),break_on_hyphens=False)
        assert len(rows)<=2,rows
        event(c['start'],c['end'],'Text',r'{\pos(1140,1020)}'+r'\N'.join(rows))
    ass.write_text('\n'.join(lines)+'\n')
    return ass
def probe(path):
    return float(sp.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',path]))
def render(i):
    tag=f'{i:02}'
    scene=json.loads(Path('voice/'+tag+'.json').read_text())
    ass=track(scene)
    src='capture/out/'+tag+'.mp4'
    dur=scene['duration']
    actual=probe(src)
    length=dur-7 if i==15 else dur
    base=[20,25,30,40,30,35,40,35,35,45,20,45,35,26,13][i-1]
    # Anchor each action to the corresponding spoken phrase. Ease extreme rates.
    ax=[0]+[x for x,y in scene['anchors'][1:]]+[base]
    ay=[0]+[.86*y+.14*length*x/base for x,y in scene['anchors'][1:]]+[length]
    warp=lambda t:float(np.interp(t,ax,ay))
    terms=[f'{(y1-y0)/(x1-x0):.7f}*clip(T-{x0},0,{x1-x0})' for x0,x1,y0,y1 in zip(ax,ax[1:],ay,ay[1:])]
    # In setpts the time variable is PTS*TB.
    timing='+'.join(terms).replace('T-', 'PTS*TB-')
    print('Render',tag,actual,'into',length,'s',flush=True)
    inputs=['-f','rawvideo','-pixel_format','yuv420p','-video_size','1920x960','-framerate','30','-i','pipe:0']
    pre=f"trim=duration={base},settb=1/90000,setpts='({timing})/TB',fps=30,tpad=stop_mode=clone:stop_duration=1,trim=end_frame={round(length*30)}"
    filt='[0:v]setsar=1'
    # Hold a closer view of particular fields while the pointer explains them.
    crops={
        4:[(3.8,13.8,302,6,1280)],
        6:[(5,12.6,80,70,1256),(13,19.8,636,64,1280),(20,25,74,232,1240)],
        8:[(23,29.6,62,244,1184)],
        9:[(13,21.8,68,204,1328),(29,34.9,708,22,1184)],
        10:[(7.6,10.6,64,144,1168),(22.5,25.8,74,174,1384)],
        12:[(33.8,38.5,94,236,1392)],
        13:[(14,23.5,298,372,1104)],
    }
    for k,(a,b,x,y,w) in enumerate(crops.get(i,[])):
        a,b=warp(a),warp(b)
        filt+=f',split=2[b{k}][z{k}];[z{k}]crop={w}:{w//2}:{x}:{y},scale=1920:960:flags=bicubic[zoom{k}];[b{k}][zoom{k}]overlay=enable=between(t\\,{a}\\,{b})'
    if i==14:
        inputs+=['-i','capture/out/16.mp4']
        filt+=f'[page];[1:v]fps=30,trim=start=0.4:end=2.5,setpts=PTS-STARTPTS+{length-2}/TB,crop=1120:560:400:400,scale=1920:960[footer];[page][footer]overlay=eof_action=pass:repeatlast=0'
    if i in cards:
        card,t=cards[i]
        t=min(warp(t),length-4)
        inputs+=['-i','out/'+card+'.mp4']
        filt+=f'[bg];[1:v]fps=30,setpts=PTS-STARTPTS+{t}/TB[insert];[bg][insert]overlay=eof_action=pass:repeatlast=0'
    filt+=f',pad=1920:1080:0:0:color=0x14352b,drawbox=x=358:y=989:w=2:h=62:c=0x4c7461:t=fill,ass={ass}'
    if i==15:
        inputs+=['-i','out/Credits.mp4']
        filt+='[base];[1:v]fps=30,trim=end_frame=210[credit];[base][credit]concat=n=2:v=1:a=0,fade=out:st='+str(dur-0.6)+':d=0.6'
    filt+=',format=yuv420p[v]'
    decoder=sp.Popen(['ffmpeg','-v','error','-threads','3','-i',src,'-vf',pre,'-pix_fmt','yuv420p','-f','rawvideo','pipe:1'],stdout=sp.PIPE)
    pointer=sp.Popen(['out/pointer'],stdin=decoder.stdout,stdout=sp.PIPE)
    decoder.stdout.close()
    run(['ffmpeg','-y','-v','error','-filter_complex_threads' ,'2',*inputs,'-filter_complex',filt,'-map','[v]','-an','-c:v','libx264','-pix_fmt','yuv420p','-threads','5','-preset','veryfast','-crf','17','-g','120','-r','30','out/'+tag+'.mp4'],stdin=pointer.stdout)
    pointer.stdout.close()
    assert pointer.wait()==decoder.wait()==0
    assert abs(probe('out/'+tag+'.mp4')-dur)<.01
def finish():
    scenes=json.loads(Path('voice/scenes.json').read_text())
    assert len(scenes)==15
    (out/'list.txt').write_text(''.join(f"file '{i:02}.mp4'\n" for i in range(1,16)))
    meta=';FFMETADATA1\ntitle=ProVision 2.0 | CMSC 122\n'
    for s in scenes:
        meta+=f"[CHAPTER]\nTIMEBASE=1/1000\nSTART={round(1000*s['start'])}\nEND={round(1000*(s['start']+s['duration']))}\ntitle={s['title']}\n"
    (out/'chapters.txt').write_text(meta)
    if not (out/'music.wav').exists(): run([sys.executable,'src/music.py'])
    run(['ffmpeg','-v','error','-y','-f','concat','-safe','0','-i','out/list.txt','-i','voice/voiceover.wav','-i','out/music.wav','-i','out/chapters.txt','-filter_complex','[1:a]pan=stereo|c0=c0|c1=c0,aresample=48000[voice];[2:a]loudnorm=I=-32:TP=-9:LRA=10,aresample=48000,volume=1.55:enable=gte(t\\,'+str(scenes[-1]['start']+scenes[-1]['duration']-7)+')[music];[voice][music]amix=inputs=2:normalize=0,alimiter=limit=0.94:latency=1:level=0[a]','-map','0:v','-map','[a]','-map_metadata','3','-map_chapters','3','-c:v','copy','-bsf:v','setts=pts=round(PTS/512)*512:dts=round(DTS/512)*512:duration=512','-c:a','aac','-b:a','192k','-movflags','+faststart','out/ProVision-2.0.mp4'])
    shutil.copy('voice/captions.srt','out/ProVision-2.0.srt')
if __name__=='__main__':
    run(['g++','-O3','src/pointer.cpp','-o','out/pointer'])
    for x in sys.argv[1:] or [*range(1,16),'finish']:
        finish() if x=='finish' else render(int(x))
