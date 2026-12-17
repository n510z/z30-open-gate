"""One preview, both profiles and immediate repeat without menu or sensor reinit."""
import recovery as run, startup as sensor, worker, mux, schedule
from session import *
from legacy import legacy
callbacks=[]
put(S+8,10)
worker.cold()
sensor.preview(4,1)
run.session.alignment=65536
for v in (2,1):
    menu.choose_profile(v)
    for i in (0,1):
        sensor.latency=1+i
        run.prepare_attempt()
        conf,record=schedule.start(2,0)
        callbacks.append(legacy())
        mux.length=([27,36] if v==1 else [30,75])[i]
        mux.capture(v,record)
        run.finish(v,'repeat',mux.length,0)
    menu.reset_profile()
assert len(run.attempts)==len(sensor.records)==len(sensor.restores)==4
(out/'repeat.json').write_text(json.dumps(dict(build=build,callbacks=callbacks,attempts=run.attempts,clips=mux.clips,
    startup=sensor.records,restores=sensor.restores),indent=2))
