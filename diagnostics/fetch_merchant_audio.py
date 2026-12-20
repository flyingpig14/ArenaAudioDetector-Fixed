from pathlib import Path
import json, subprocess, concurrent.futures, soundfile as sf, hashlib
base=Path(__file__).resolve().parents[1]
catalog=json.loads((base/'diagnostics/abibuilder-catalog.json').read_text(encoding='utf-8'))
out=base/'diagnostics/merchant-audio';out.mkdir(exist_ok=True)
# All public groups provide held-out negative controls for the red-item bank.
def fetch(s):
 rows=[]
 for action in ('pickup','drop'):
  name=s[action]; url='https://abibuilder.com/audio/merchant/'+name+'.ogg'
  p=out/(name+'.ogg')
  if not p.exists():
   subprocess.run(['curl.exe','-sS','-L','--fail','--retry','2','--max-time','30',url,'-o',str(p)],check=True)
  y,sr=sf.read(p,dtype='float32',always_2d=True)
  wav=out/(str(s['id']).zfill(2)+'_'+action+'.wav');sf.write(wav,y,sr,subtype='PCM_16')
  rows.append(dict(group=s['id'],action=action,url=url,file=wav.name,sr=sr,samples=len(y),channels=y.shape[1],sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
 return rows
rows=[]
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
 for result in pool.map(fetch,catalog['sounds']):rows.extend(result)
(out/'manifest.json').write_text(json.dumps(rows,indent=2),encoding='utf-8')
print('Downloaded and decoded',len(rows),'public sounds')
