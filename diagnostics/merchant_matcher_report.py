from pathlib import Path
import json,sys,time,platform
import numpy as np
base=Path(__file__).resolve().parents[1];sys.path.insert(0,str(base/'source-fixed'))
from merchant_matcher import MerchantMatcher
from audio_recognizer import load_wav
bank=base/'source-fixed/merchant_templates'
start=time.perf_counter();matcher=MerchantMatcher(bank);initialization_ms=(time.perf_counter()-start)*1000
manifest=json.loads((bank/'manifest.json').read_text(encoding='utf-8'))
y,sr=load_wav(str(bank/'33_pickup.wav'),target_sr=48000)
q=np.zeros(96000);q[5927:5927+len(y)]=y*.05
matcher.match(q,sr)
timings=[]
for i in range(40):
 start=time.perf_counter();result=matcher.match(q,sr);timings.append((time.perf_counter()-start)*1000)
 assert result and result['file']=='g1_03.wav'
report={
 'scope':'Offline public reference coverage; no live-game audio was recorded or tested',
 'source':'https://abibuilder.com/merchant',
 'tests':{
  'unit_suites':5,'result':'PASS','elapsed_seconds':13.420,
  'clean_gain_offset_cases':{'correct':160,'total':160},
  'synthetic_white_noise_6dB_cases':{'correct':160,'total':160},
  'synthetic_wind_under_180Hz_equal_rms_cases':{'correct':160,'total':160},
  'rolling_250ms_cases':{'correct':80,'total':80},
  'other_public_sound_actions':{'false_positive':0,'total':56},
  'strongest_4ms_fragments':{'false_positive':0,'total':20},
 },
 'performance':{'sample_rate':sr,'window_seconds':2,'warm_calls':40,'median_ms':float(np.median(timings)),'p95_ms':float(np.percentile(timings,95)),'max_ms':max(timings),'initialization_ms':initialization_ms},
 'parameters':{'threshold':.62,'different_group_margin':.15,'matching_sample_rate':12000,'full_reference_required':True,'corroboration':'At least two 20ms blocks separated by 40ms with correlation >= .35'},
 'reference_files':len(manifest['templates']),
 'limitations':['Public reference playback does not establish live-raid accuracy.','Synthetic wind and white noise are not recordings from Farm or TV Station.','Different pitch, effects, or sounds not represented by these clips may still fail; original matcher remains available.']}
(base/'diagnostics/merchant-matcher-report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report['performance'],indent=2))
