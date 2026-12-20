import sys,json,time
from pathlib import Path
import numpy as np
base=Path(__file__).resolve().parents[1];sys.path.insert(0,str(base/'source-fixed'))
from audio_recognizer import *
sys.stdout.reconfigure(encoding='utf-8')
db=FingerprintDB(str(base/'source-fixed'))
expected={6:'g4_common.wav',10:'g2_common.wav',14:None,18:'g3_common.wav',22:'g5_common.wav',28:'g1_05.wav',30:'g1_02.wav',32:'g1_01.wav',33:'g1_03.wav',36:'g6_common.wav'}
manifest=json.loads((base/'diagnostics/merchant-audio/manifest.json').read_text())
rows=[]
for m in manifest:
 y,sr=load_wav(str(base/'diagnostics/merchant-audio'/m['file']))
 r=recognize_audio(y,sr,db,return_all=True)
 r.pop('scores');r.update(group=m['group'],action=m['action'],duration=len(y)/sr,peak=float(abs(y).max()),expected=expected.get(m['group']))
 r['accepted']=r['score']>=.4 and r['margin']>=.2
 r['correct']=r['accepted'] and (r['best']==r['expected'] or m['group']==33 and r['best']=='g1_04.wav')
 rows.append(r)
 if m['group'] in expected: print(m['group'],m['action'],round(r['duration'],3),r['best'],round(r['score'],3),round(r['margin'],3),r['correct'])
(base/'diagnostics/merchant-baseline-results.json').write_text(json.dumps(rows,indent=2),encoding='utf-8')
print('Red:',sum(x['correct'] for x in rows if x['group'] in expected),'/20; negatives false:',sum(x['accepted'] for x in rows if x['group'] not in expected))
