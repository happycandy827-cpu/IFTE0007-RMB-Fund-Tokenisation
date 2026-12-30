"""One call or one raw final answer for the active supervisor. No chain transport."""
import json, os, re, sys, time, fcntl
from pathlib import Path
here=Path(__file__).resolve().parent
work=Path('<session-directory>')
rid,name,arg=sys.argv[1:]
if (not re.fullmatch('[0-9a-f]{32}',rid) or (here/'run-id').read_text()!=rid or
    name not in {'read_snapshot','read_evidence','calculate_redemption','candidate_proposal','validation_status','record_output'} or
    len(arg.encode())>32768 or not sys.flags.isolated):
    sys.exit('Denied')
with (work/'active').open('rb') as lock:
    fcntl.flock(lock,fcntl.LOCK_EX)
    if lock.read()!=rid.encode() or (work/'closed').exists() or time.time()>=1797624330:
        sys.exit('No active session')
    i=next(i for i in range(16) if not (work/f'{i}.in').exists())
    def put(p,raw):
        with p.with_suffix('.partial').open('xb') as f:f.write(raw)
        os.rename(p.with_suffix('.partial'),p)
    put(work/f'{i}.in',json.dumps([rid,name,arg],ensure_ascii=False).encode())
    result=work/f'{i}.reply'
    for _ in range(900):
        if result.exists():
            response=json.loads(result.read_bytes())
            print(response['text'])
            sys.exit(response['exitCode'])
        time.sleep(.05)
    sys.exit('Supervisor unavailable. Do not retry.')
