from pathlib import Path
import os,json,re,sys
id=sys.argv[1]
import subprocess,datetime
assert re.fullmatch(r'ws-01-[a-z0-9-]{1,34}',id)
params={'sessionKey':'agent:main:explicit:'+id,'limit':60}
result=json.loads(subprocess.check_output(['openclaw','--profile',os.environ.get('IG_PROFILE','igvault'),'gateway','call','chat.history','--json','--params',json.dumps(params)]))
records=[]
for m in result['messages']:
 if m.get('role') not in ('assistant','toolResult','tool'):continue
 if m.get('role')=='assistant':
  for c in m.get('content',[]):
   if isinstance(c,dict) and c.get('type') in ['toolCall','tool_use'] and c.get('name')=='exec':
    cmd=c.get('arguments',c.get('input',{})).get('command','')
    if not re.fullmatch(r'ig (?:summary|history|ecc|reserves|report (?:review|escalate|insufficient))',cmd.strip()):raise ValueError('Unexpected command in WS-01 review')
    records.append({'at':m.get('timestamp'),'command':cmd.strip(),'model':m.get('model'),'tool':'exec'})
 if m.get('role') in ['toolResult','tool'] and m.get('toolName')=='exec' and records:
  content=' '.join(k.get('text','') for k in m.get('content',[]) if isinstance(k,dict) and k.get("type")=="text")
  details=m.get('details',{})
  records[-1].update({'status':details.get('status'),'exit':details.get('exitCode'),'ms':details.get('durationMs')})
  if 'out/report.md' in content and 'out/report.json' in content:records[-1]['saved']=['out/report.md','out/report.json']
  if isinstance(records[-1].get('at'),(int,float)):records[-1]['at']=datetime.datetime.fromtimestamp(records[-1]['at']/1000,datetime.timezone.utc).isoformat()
print(json.dumps(records))
dest=Path('local/proof')/id/'events.json'
dest.write_text(json.dumps(records,indent=2)+'\n')

