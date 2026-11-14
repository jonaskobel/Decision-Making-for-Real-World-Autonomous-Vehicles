import json
from pathlib import Path
from collections import Counter
from heapq import merge
from contextlib import ExitStack
from mcap.reader import make_reader
from mcap_ros2.decoder import DecoderFactory
from datetime import datetime, timezone
TOPICS=['/vehicle/status/control_mode','/api/autoware/get/engage','/system/operation_mode/state','/api/operation_mode/state','/control/vehicle_cmd_gate/operation_mode','/control/current_gate_mode','/edgar/can/gateway_states']
root=Path('/Users/jonaskobel/Documents/Semesterarbeit/scen2')
output={}
for directory in sorted(root.iterdir()):
 paths=sorted(directory.glob('*.mcap'))
 if not paths:continue
 with ExitStack() as stack:
  readers=[make_reader(stack.enter_context(p.open('rb')),decoder_factories=[DecoderFactory()]) for p in paths]
  start=min(r.get_summary().statistics.message_start_time for r in readers)
  end=max(r.get_summary().statistics.message_end_time for r in readers)
  streams=[r.iter_decoded_messages(topics=TOPICS) for r in readers]
  counts={}; changes={}; last={}; previous={}; gaps={}; all_records=[]
  for record in merge(*streams,key=lambda r:r.message.log_time):
   topic=record.channel.topic; obj=record.decoded_message; ts=record.message.log_time
   fields= ['mode'] if topic=='/vehicle/status/control_mode' else ['engage'] if topic.endswith('/engage') else ['data'] if topic.endswith('gate_mode') else ['ignition','hdm_state','thi_state','si_state','vi_state','gi_state','gw_state','ai_state','ebi_state'] if topic.endswith('gateway_states') else ['mode','is_autoware_control_enabled','is_in_transition']
   vals={k:getattr(obj,k) for k in fields}
   key=json.dumps(vals,sort_keys=True); counts.setdefault(topic,Counter())[key]+=1
   gap=(ts-previous[topic])/1e9 if topic in previous else None
   if gap is not None:gaps[topic]=max(gaps.get(topic,0),gap)
   if last.get(topic)!=vals:
    stamp=getattr(obj,'stamp',getattr(getattr(obj,'header',None),'stamp',None))
    source_ns=stamp.sec*10**9+stamp.nanosec if stamp else None
    item={'log_ns':ts,'relative_s':round((ts-start)/1e9,9),'source_ns':source_ns,'last_previous_log_ns':previous.get(topic),'values':vals}
    changes.setdefault(topic,[]).append(item)
   last[topic]=vals; previous[topic]=ts
  output[directory.name]={'paths':[str(p) for p in paths],'start_ns':start,'end_ns':end,'duration_s':(end-start)/1e9,'changes':changes,'counts':{t:dict(c) for t,c in counts.items()},'max_gap_s':gaps}
  print('SCENE',directory.name,'start',start,'duration',(end-start)/1e9,flush=True)
  for topic,events in changes.items():
   print(topic,'counts',sum(counts[topic].values()),'max_gap',gaps.get(topic),flush=True)
   for e in events:print(e,flush=True)
Path('/private/tmp/control_modes_local.json').write_text(json.dumps(output,indent=2))
