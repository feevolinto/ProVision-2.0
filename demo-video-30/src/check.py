"""Inspect the master and measure captions in decoded video frames."""
from pathlib import Path
import json,subprocess as sp,sys
import numpy as np
from PIL import Image
movie='out/ProVision-2.0.mp4'
sp.run([sys.executable,'docs/verify.py'],check=True)
sp.run([sys.executable,'docs/timeline.py',movie],check=True)
scenes=json.loads(Path('voice/scenes.json').read_text())
cues=[s['start']+(c['start']+c['end'])/2 for s in scenes for c in s['captions']]
def ff(*args):
    return sp.check_output(['ffmpeg','-v','error','-xerror','-threads','6',*args])
selection='+'.join('('+'+'.join(f'eq(round(t*30),{round(t*30)})' for t in cues[i:i+14])+')' for i in range(0,len(cues),14))
raw=ff('-i',movie,'-vf',f"select='{selection}',crop=1920:120:0:960,format=gray",'-fps_mode','passthrough','-f','rawvideo','-')
imgs=np.frombuffer(raw,dtype=np.uint8).reshape(len(cues),120,1920)
for i,img in enumerate(imgs):
    yy,xx=np.where(img[:,365:]>158)
    if not len(xx) or xx.min()<3 or xx.max()>1550 or yy.min()<2 or yy.max()>117:
        raise ValueError(f'Check caption {i+1} near {cues[i]} seconds')
print('Checked visible captions at',len(imgs),'midpoints')
# Pick representative moments at source resolution, then downsample for review.
contact=Image.new('RGB',(3*512,6*288))
for j,t in enumerate([s['start']+s['duration']*r for s,r in zip(scenes,[.18,.3,.81,.27,.67,.48,.36,.4,.54,.21,.9,.8,.52,.7,.35])]+[scenes[9]['start']+31,scenes[-1]['start']+14,scenes[-1]['start']+17]):
    data=ff('-ss',str(t),'-i',movie,'-vf','scale=512:288','-frames:v','1','-pix_fmt','rgb24','-f','rawvideo','-')
    contact.paste(Image.frombytes('RGB',(512,288),data),(j%3*512,j//3*288))
contact.save('out/frames.jpg',quality=92)
