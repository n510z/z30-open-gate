"""Independent C1.20 movie-settings conversion and publication matrix."""
import startup as q
from session import *
assert not sys.flags.optimize
rows=[]
for area in range(4):
    for rate in (4,5):
        for branch in (0,1):
            q.input_data(rate)
            u.mem_write(q.ev,bytes(0xa0))
            put(q.ev+0x2c,1)
            raw=q.submit_preview(rate,branch,area)
            q.messages.clear()
            assert not q.eventq
            call(0x101fba44)
            assert q.eventq==[1] and len(q.messages)==1,(area,rate,branch,q.eventq,q.messages)
            # Dispatch just the firmware's own queued task in a model
            # with preview power already available. Never invoke REC.
            call(0x100eff0e,q.eventq.pop())
            assert read(q.descriptor,148)==raw
            assert q.messages==[bytes((5,0,rate,3*(area%2),0,2)).hex()]
            assert q.results==[0,0] and q.switches==[branch] and q.windows()==[[308,3174]]
            assert read(q.statep+0x5f,1)[0]==rate and read(0xc239bbe4,1)[0]==rate
            rows.append(dict(**q.descriptor_checks[-1],message=q.messages[0]))
            q.clear_trace()
assert len(rows)==16
(out/'descriptor.json').write_text(json.dumps(dict(module=build['module'],cases=rows),indent=2))
print('PASS 16 C1.20 preview descriptors and event-1 conversions')
