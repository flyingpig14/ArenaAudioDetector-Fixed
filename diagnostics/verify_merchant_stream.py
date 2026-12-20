"""Public-asset replay through the actual GUI match_loop; no device access."""
from pathlib import Path
import json,sys,time,threading,queue
from types import SimpleNamespace
from collections import deque
import numpy as np
BASE=Path(__file__).resolve().parents[1];ROOT=BASE/'source-fixed';sys.path.insert(0,str(ROOT))
from main import App
from matcher import AudioMatcher
from audio_recognizer import load_wav
sys.stdout.reconfigure(encoding='utf-8')
rows=json.loads((BASE/'diagnostics/merchant-audio/manifest.json').read_text())
expected={6:'g4_common.wav',10:'g2_common.wav',14:'g7_common.wav',18:'g3_common.wav',22:'g5_common.wav',28:'g1_05.wav',30:'g1_02.wav',32:'g1_01.wav',33:'g1_03.wav',36:'g6_common.wav'}
matcher=AudioMatcher(str(ROOT));results=[];rng=np.random.default_rng(4120)
class Capture:
 samplerate=48000
 def __init__(self,y,event):self.parts=deque(np.split(np.pad(y,(0,(-len(y))%12000)),range(12000,((len(y)+11999)//12000)*12000,12000)));self.event=event
 def get_audio_chunk(self,t):
  if not self.parts:self.event.set();return None
  return self.parts.popleft()
for row in rows:
 if row['group'] not in expected:continue
 y,sr=load_wav(str(BASE/'diagnostics/merchant-audio'/row['file']),target_sr=48000)
 for offset,gain in ((.013,.7),(.233,.05),(.247,.7)):
  z=np.concatenate([np.zeros(int(offset*sr)),y*gain,np.zeros(24000)]).astype(np.float32)
  ev=threading.Event();fake=SimpleNamespace(_window_chunks=8,paused=False,trigger_level=.001,last_trigger=0.,ui_q=queue.Queue())
  matcher._last_match.clear()
  start=time.perf_counter();App.match_loop(fake,Capture(z,ev),matcher,SimpleNamespace(process=lambda x:x),ev)
  hits=[]
  while not fake.ui_q.empty():
   m=fake.ui_q.get_nowait()
   if m[0]=='result':hits.append(m[2]['file'])
  correct=any(h==expected[row['group']] or row['group']==33 and h=='g1_04.wav' for h in hits)
  wrong=[h for h in hits if h!=expected[row['group']] and not(row['group']==33 and h=='g1_04.wav')]
  results.append(dict(group=row['group'],action=row['action'],offset=offset,gain=gain,hits=hits,correct=correct,wrong=wrong,ms=(time.perf_counter()-start)*1000))
failed=[r for r in results if not r['correct'] or r['wrong']]
negative_hits=[]
for row in rows:
 if row['group'] in expected:continue
 y,sr=load_wav(str(BASE/'diagnostics/merchant-audio'/row['file']),target_sr=48000)
 z=np.concatenate([np.zeros(11184),y*.7,np.zeros(24000)]).astype(np.float32)
 ev=threading.Event();fake=SimpleNamespace(_window_chunks=8,paused=False,trigger_level=.001,last_trigger=0.,ui_q=queue.Queue())
 matcher._last_match.clear()
 App.match_loop(fake,Capture(z,ev),matcher,SimpleNamespace(process=lambda x:x),ev)
 hits=[]
 while not fake.ui_q.empty():
  m=fake.ui_q.get_nowait()
  if m[0]=='result':hits.append(m[2]['file'])
 if hits:negative_hits.append(dict(group=row['group'],action=row['action'],hits=hits))
report=dict(negative_cases=56,negative_hits=negative_hits,cases=len(results),correct=sum(r['correct'] for r in results),wrong=sum(bool(r['wrong']) for r in results),failed=failed,results=results,liveRaidValidated=False)
(BASE/'diagnostics/merchant-stream-results.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in report.items() if k!='results'},ensure_ascii=False,indent=2))
sys.exit(bool(failed or negative_hits))
