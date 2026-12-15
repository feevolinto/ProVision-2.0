"""Bundle editable project and reusable takes without libraries or private settings."""
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
files=set()
for pattern in ['README.md','.gitignore','package*.json','src/*.py','src/*.cpp','src/*.mjs','src/*.jsx','docs/*.md','docs/*.py','capture/*.cjs','capture/*.sh','capture/*.md','capture/out/??.mp4','voice/*.py','voice/*.txt','voice/*.srt','voice/*.json','voice/*.md','voice/.gitignore','voice/voiceover.wav','voice/??.wav','out/frames.jpg','out/*.srt','out/production-checks.txt']:
    files.update(Path('.').glob(pattern))
assert len([f for f in files if f.suffix=='.mp4'])==16
with ZipFile('out/ProVision-30fps-editable.zip','w',ZIP_DEFLATED,compresslevel=2) as z:
    for path in sorted(files):z.write(path,Path('demo-video-30')/path)
with ZipFile('out/ProVision-30fps-editable.zip') as z:
    assert z.testzip() is None
    print('Verified archive with',len(z.namelist()),'files')
