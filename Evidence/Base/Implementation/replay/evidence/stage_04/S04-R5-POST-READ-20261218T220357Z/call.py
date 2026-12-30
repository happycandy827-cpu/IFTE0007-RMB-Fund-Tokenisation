"""Single-use relay. No provider or key interfaces."""
from pathlib import Path
import json, sys, os, time
base=Path(__file__).resolve().parent.parent/'runs/d78247b476864d5a9fea95fafb563b17'
name,arg=sys.argv[1:]
if not (base/'active.json').is_file() or (base/'final.json').exists() or time.time()>=json.loads((base/'active.json').read_bytes())['deadline']:
    sys.exit('Inactive')
if name=='read_final' and arg=='{}':
    i='01'
elif name=='record_output' and (base/'return-01.json').is_file() and 2<len(arg.encode())<=12000:
    i='02'
else:sys.exit('Denied')
os.umask(0o077)
marker=base/('input-'+i+'.json')
with marker.open('xb') as f:
    f.write(arg.encode('utf8'))
    f.flush()
    os.fsync(f.fileno())
(base/('ready-'+i)).touch(exist_ok=False)
response=base/('return-'+i+'.json')
until=time.monotonic()+20
while time.monotonic()<until:
    if (base/('done-'+i)).exists():
        print(json.dumps(json.loads(response.read_bytes()),separators=(',',':'),ensure_ascii=False))
        break
    time.sleep(.08)
else:sys.exit('No response. Stop.')
