"""Verify fail-closed behavior, including when ROM sets ready despite SPI failure."""
import sys
from denied import *
mode=sys.argv[1]
assert mode in ('bus','timeout') and not sys.flags.optimize
v=1 if mode=='bus' else 2
q.cold_input(3+v)
menu.choose_profile(v)
for name,address,bad in [('no_descriptor',q.descriptor+0x24,0),('bad_header',q.image+0xe0014,0),
                         ('old_area',q.descriptor+0x27,2),('alt_area',q.descriptor+0x27,3),
                         ('bad_rate',q.descriptor+0x29,1),('resume_without_power',q.descriptor,2)]:
    old=read(address,1)
    u.mem_write(address,bytes([bad]))
    deny(v,name)
    assert not q.boot_calls and not q.eventq and not getw(q.ev+0x2c)[0]
    u.mem_write(address,old)
q.emit_error=mode=='bus'
q.latency=0 if mode=='bus' else 100
deny(v,mode)
if mode=='timeout':
    assert q.eventq==[1] and q.passes==100 and not q.power
    # Only the pending message is delivered after the caller timed out.
    call(0x100eff0e,q.eventq.pop())
    q.capture_boot()
    assert q.cold_log[0]['statuses']==[0]*3
else:
    assert q.cold_log[0]['statuses'][-1]!=0,q.cold_log
assert q.power==[['0x100efb30',4,1]]
assert getw(q.ev+0x2c)[0]==1 and not q.eventq
deny(v,'reject_untrusted_ready')
assert not q.results and not q.windows() and not q.eventq
assert len(q.cold_log)==1
(out/f'cold-{mode}.json').write_text(json.dumps(dict(module=build['module'],boot=q.cold_log[0],
    cases=denials),indent=2))
print('PASS cold',mode,'ready word alone cannot authorize recording')
