from pathlib import Path
from mcap.reader import make_reader
from mcap_ros2.decoder import DecoderFactory
from datetime import datetime
from zoneinfo import ZoneInfo
from collections import Counter
import json

def local(ns):
    return datetime.fromtimestamp(ns/1e9, ZoneInfo('Europe/Berlin')).isoformat()

out = {'scope':'Read-only analysis of countscen1.1 and countscen1.2 2025 split MCAP clips', 'timestamp_basis':'relative seconds from earliest MCAP log_time over every file of scene', 'mode_enum':{'NO_COMMAND':0,'AUTONOMOUS':1,'AUTONOMOUS_STEER_ONLY':2,'AUTONOMOUS_VELOCITY_ONLY':3,'MANUAL':4,'DISENGAGED':5,'NOT_READY':6}, 'scenes':[]}
for scene in ['countscen1.1','countscen1.2']:
    root=Path('/Volumes/DRIVE-N-GO/rosbags/countscen1')/scene
    files=[]
    for p in sorted(root.glob('*.mcap')):
        with p.open('rb') as f:
            summary=make_reader(f).get_summary()
            files.append({'path':str(p),'start_ns':summary.statistics.message_start_time,'end_ns':summary.statistics.message_end_time})
    start=min(p['start_ns'] for p in files)
    end=max(p['end_ns'] for p in files)
    result={'scene':scene,'files':files,'start_ns':start,'end_ns':end,'start_local':local(start),'duration_s':(end-start)/1e9,'topics':{},'control_mode_transitions':[],'gateway_transitions':[],'signal_ranges':{}}
    mode_rows=[]
    for p in root.glob('*vehicle*.mcap'):
        with p.open('rb') as f:
            reader=make_reader(f,decoder_factories=[DecoderFactory()])
            summary=reader.get_summary()
            wanted=['/vehicle/status/control_mode','/edgar/can/gateway_states','/edgar/can/steering_vw','/edgar/can/powertrain1','/vehicle/status/velocity_status']
            for c in summary.channels.values():
                if c.topic in wanted:
                    result['topics'][c.topic]={'schema_name':summary.schemas[c.schema_id].name,'schema':summary.schemas[c.schema_id].data.decode(),'count':summary.statistics.channel_message_counts[c.id]}
            prevmode=None
            prevgateway=None
            for schema,c,m,d in reader.iter_decoded_messages(topics=wanted):
                t=(m.log_time-start)/1e9
                if c.topic.endswith('control_mode'):
                    stamp=d.stamp.sec*10**9+d.stamp.nanosec
                    row={'log_ns':m.log_time,'relative_s':t,'source_ns':stamp,'source_local':local(stamp),'mode':d.mode}
                    if d.mode!=prevmode:
                        row['previous_report']=dict(mode_rows[-1]) if mode_rows else None
                        result['control_mode_transitions'].append(row)
                        prevmode=d.mode
                    mode_rows.append({k:v for k,v in row.items() if k!='previous_report'})
                elif c.topic.endswith('gateway_states'):
                    vals={k:getattr(d,k) for k in ['hdm_state','thi_state','si_state','vi_state','gi_state','gw_state','ai_state','ebi_state']}
                    if vals!=prevgateway:
                        result['gateway_transitions'].append({'log_ns':m.log_time,'relative_s':t,'values':vals})
                        prevgateway=vals
                else:
                    field={'/edgar/can/steering_vw':'steering_wheel_torque','/edgar/can/powertrain1':'throttle_pedal_pos','/vehicle/status/velocity_status':'longitudinal_velocity'}[c.topic]
                    val=getattr(d,field)
                    entry=result['signal_ranges'].setdefault(c.topic,{'field':field,'min':val,'max':val})
                    entry['min']=min(entry['min'],val);entry['max']=max(entry['max'],val)
    result['mode_counts']=dict(Counter(r['mode'] for r in mode_rows))
    result['first_mode_report']=mode_rows[0]
    result['last_mode_report']=mode_rows[-1]
    result['max_report_gap_s']=max((mode_rows[i]['log_ns']-mode_rows[i-1]['log_ns'])/1e9 for i in range(1,len(mode_rows)))
    commands=[]
    for p in root.glob('*control*.mcap'):
        with p.open('rb') as f:
            for _,_,m,d in make_reader(f,decoder_factories=[DecoderFactory()]).iter_decoded_messages(topics=['/control/command/control_cmd']):commands.append(m.log_time)
    result['control_commands']={'count':len(commands),'first_relative_s':(commands[0]-start)/1e9,'last_relative_s':(commands[-1]-start)/1e9}
    from bisect import bisect_right
    times=[r['log_ns'] for r in mode_rows]
    manual_commands=0
    for t in commands:
        i=bisect_right(times,t)-1
        if i>=0 and mode_rows[i]['mode']==4: manual_commands+=1
    result['control_commands']['count_while_latest_mode_manual']=manual_commands
    result['interpretation_limits']=['MANUAL mode explicitly identifies lack of autonomous actuation authority, but status alone does not prove which person supplied each physical control input.','CAN gateway integer states have no embedded enum definitions; synchronized changes corroborate mode transitions but exact gateway semantics are not established from this schema.','Stack control commands are recorded during MANUAL, so their presence does not prove actuation authority.']
    out['scenes'].append(result)
Path('/private/tmp/ros_control_2025_evidence.json').write_text(json.dumps(out,ensure_ascii=False,indent=2))
print('/private/tmp/ros_control_2025_evidence.json')
