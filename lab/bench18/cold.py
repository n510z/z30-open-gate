"""REC with the native sensor-ready word and timing state initially zero.
The host supplies descriptor/table inputs but never sends event 1 or 32.
"""
import sys
import recovery as run, startup as sensor, worker, mux, schedule
from session import *
from legacy import legacy
import frontend
v=int(sys.argv[1])
assert v in (1,2) and not sys.flags.optimize
put(S+8,10)
worker.cold()
run.session.alignment=65536
sensor.cold_input(3+v,full_sequence=True)
screen=menu.choose_profile(v)
sensor.latency=2
run.prepare_attempt()
assert not getw(sensor.ev+0x2c)[0] and not sensor.eventq and not sensor.boot_calls
isp=[frontend.capture(0,'armed')]
conf,record=schedule.start(1+v,0)
assert len(sensor.cold_log)==1 and getw(sensor.ev+0x2c)[0]==1
boot=sensor.cold_log[0]
assert boot['power']==[['0x100efb30',4,1]] and boot['statuses']==[0]*3
assert boot['windows']==[[308,3174]] and boot['scheduled'][0][:2]==[1,3]
assert boot['rate']==boot['cached']==3+v and boot['descriptor_unchanged']
assert sensor.records[-1]['rate']==6-v
assert record[:2]==([3840,2560] if v==1 else [3216,2160])
isp.append(frontend.capture(v,'recording'))
callbacks=legacy()
mux.length=120
mux.capture(v,record)
run.finish(v,'cold',mux.length,0)
isp.append(frontend.capture(0,'stopped'))
menu.reset_profile()
assert sensor.power==boot['power'] and getw(sensor.ev+0x2c)[0]==1 and not sensor.eventq
assert not getw(enabled)[0] and not getw(running)[0] and not getw(clip)[0]
assert len(sensor.cold_log)==len(sensor.records)==len(sensor.restores)==1
(out/f'cold-{v}.json').write_text(json.dumps(dict(build=build,frontend=isp,menu=screen,boot=boot,
    callbacks=callbacks,attempt=run.attempts[0],clip=mux.clips[0],start=sensor.records[0],
    stop=sensor.restores[0],scope='Virtual sensor task cold start only. Synthetic image, codec and card.'),indent=2))
