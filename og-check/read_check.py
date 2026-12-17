"""Read only OG CHECK records from a local Wonder Lantern WL.CFG. No writes to the card."""
import argparse,json,struct
from pathlib import Path
A=0x3141474f
B=0x3142474f
def describe(words):
    run,meta,counts,observations=words
    def classes(mask):
        return [lab for bit,lab in [(1,"zero"),(2,"emulator_marker"),(4,"other_aligned_pointer"),(8,"unexpected")] if mask&bit]
    d=classes(meta&15)
    b=classes((meta>>4)&15)
    def sample(i):
        n=(counts>>(8*i))&255
        return None if n==255 else n
    total=meta>>16
    ring=observations>>16
    other=observations&65535
    index=(meta>>12)&15
    if index>3:raise ValueError('invalid selection')
    md=('All','Drive','Bank 3','Buffers')[index]
    track=index in (0,3)
    if bool(d)!=(index in (0,1)) or bool(b)!=(index in (0,2)):
        raise ValueError('unexpected fields for selected test')
    if not track and (counts or observations or meta&0xf00):
        raise ValueError('unexpected ring data')
    if not (run and 1<=total<=1200 and ring<=total and other<=total):
        raise ValueError('invalid counters or flags')
    result=dict(session=run,tests=md,samples=total,drive_slot=d or None,bank3_slot=b or None,
        bank3_contents="NOT READ",non_photo_view_samples=other,ring_handle_samples=ring,
        counter_first=sample(0),counter_last=sample(1),peak_in_range=sample(2),
        peak_with_handle=sample(3) if ring else None,
        observed_with_handle=[n for flag,n in [(2048,30),(512,40),(1024,60)] if meta&flag],
        counter_above_254=bool(meta&256),recording_proven=False)
    if not track:
        for field in ['non_photo_view_samples','ring_handle_samples','counter_first','counter_last',
                      'peak_in_range','observed_with_handle','counter_above_254']:
            result[field]=None
    return result
def decode(raw):
    if len(raw)<8 or raw[:4]!=b'WLCF':raise ValueError('Not a Wonder Lantern WL.CFG file')
    n=struct.unpack_from('<I',raw,4)[0]
    warnings=[]
    if n>32 or len(raw)!=8+24*n:warnings.append('Unexpected file length or record count. Recovery is partial.')
    found={}
    for i in range(min(n,32,(len(raw)-8)//24)):
        tag,a,b,c,d,check=struct.unpack_from('<6I',raw,8+i*24)
        if tag not in (A,B):continue
        label='initial' if tag==A else 'summary'
        if (tag^a^b^c^d^check)!=0xffffffff:
            warnings.append(label+': checksum mismatch')
            continue
        try: row=describe((a,b,c,d))
        except ValueError as e:
            warnings.append(label+': '+str(e))
            continue
        if label in found:warnings.append('Duplicate '+label)
        found[label]=row
    if not found:raise ValueError('No valid OG CHECK record. Check the other WL.CFG and the menu status. '+str(warnings))
    newest=max(v["session"] for v in found.values())
    records={k:v for k,v in found.items() if v["session"]==newest}
    if len(records)!=len(found):warnings.append("Ignored older session.")
    if len(records)<2:warnings.append('Only one record is available for this session.')
    pair=len(records)==2
    if pair and records['initial']['tests']!=records['summary']['tests']:
        warnings.append('Different test selections. Do not combine these records.')
        pair=False
    if 'summary' in records and records['summary']['ring_handle_samples']==0:
        warnings.append('No ring handle observed. Counter comparison unavailable.')
    return dict(session=newest,complete_pair=pair,warnings=warnings,records=records,
       limits="Only observed fields. No calibration dump, no verification of a clip, no Open Gate activation. Compare with menu status to exclude an older run.")
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input',type=Path,help='Card root or path to WL.CFG')
    parser.add_argument('--out',type=Path,help='Optional new local JSON, never overwrite')
    args=parser.parse_args()
    choices=[args.input/'Z30/WL.CFG',args.input/'WL.CFG'] if args.input.is_dir() else [args.input]
    reports=[]
    for index,p in enumerate(choices):
        if not p.is_file():continue
        try:
            if p.stat().st_size>800:raise ValueError("Wrong size")
            row=decode(p.read_bytes())
            row['source']=['Z30/WL.CFG','WL.CFG'][index] if len(choices)>1 else 'WL.CFG'
            reports.append(row)
        except (ValueError,OSError) as e:print('Skipped',p.name,str(e))
    if not reports:parser.error('No readable OG CHECK records.')
    text=json.dumps(reports,indent=2)
    print(text)
    if args.out:
        if args.out.suffix.lower()!='.json':parser.error('Choose a new local .json file')
        with args.out.open('x',encoding='utf8') as f:f.write(text+'\n')
