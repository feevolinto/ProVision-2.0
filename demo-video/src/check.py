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
selection='+'.join('('+'+'.join(f'eq(n,{round(t*60)})' for t in cues[i:i+14])+')' for i in range(0,len(cues),14))
raw=ff('-i',movie,'-vf',f"select='{selection}',crop=1920:120:0:960,format=gray",'-fps_mode','passthrough','-f','rawvideo','-')
imgs=np.frombuffer(raw,dtype=np.uint8).reshape(len(cues),120,1920)
for i,img in enumerate(imgs):
    yy,xx=np.where(img[:,365:]>158)
    if not len(xx) or xx.min()<3 or xx.max()>1550 or yy.min()<2 or yy.max()>117:
        raise ValueError(f'Check caption {i+1} near {cues[i]} seconds')
print('Checked visible captions at',len(imgs),'midpoints')
# Pick representative moments at source resolution, then downsample for review.
contact=Image.new('RGB',(3*512,6*288))
for j,t in enumerate([3,24,70,85,136,161,193,234,273,299,329,352,390,418,452,468,475,480]):
    data=ff('-ss',str(t),'-i',movie,'-vf','scale=512:288','-frames:v','1','-pix_fmt','rgb24','-f','rawvideo','-')
    contact.paste(Image.frombytes('RGB',(512,288),data),(j%3*512,j//3*288))
contact.save('out/frames.jpg',quality=92)
