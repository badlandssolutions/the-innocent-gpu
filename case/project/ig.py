#!/usr/local/bin/python3
"""The Innocent GPU: inspect an offline fixture and cite the evidence.
No network, driver, privileged action or service client is used here.
"""
import csv, json, hashlib, sys, re
from pathlib import Path
from datetime import datetime, timezone
from xml.etree import ElementTree as ET
from decimal import Decimal
RAW=Path('/opt/ig/raw')
OUT=Path('/sandbox/workspace/out')
def read(name):return (RAW/name).read_text(encoding="utf-8-sig")
def require(value,msg):
    if not value: raise ValueError(msg)
def get_sample(p):
    rows=list(csv.DictReader(p.read_text(encoding='utf-8-sig').splitlines(),skipinitialspace=True))
    require(len(rows)==1,'Expected one device per snapshot')
    return rows[0]
def measure():
    manifest=json.loads(read('capture.json'))+json.loads(read('capture_later.json'))
    require(len(manifest)==12 and len({m['file'] for m in manifest})==12,'Incomplete manifest')
    for item in manifest:
        f=RAW/item['file']
        require(f.parent==RAW and f.is_file() and not f.is_symlink(),'Invalid input name')
        require(hashlib.sha256(f.read_bytes()).hexdigest()==item['sha256'],'Changed input '+f.name)
    files=list(RAW.glob('05_sample_*.csv'))+[RAW/'08_later.csv']
    require(len(files)==6,'Incomplete sample set')
    rows=sorted([(get_sample(f),f.name) for f in files],key=lambda x:x[0]['timestamp'])
    r=rows[-1][0]
    def fromrow(k):return r['remapped_rows.'+k]
    def number(x):
        if x.strip() in ('N/A','[N/A]',''):return None
        return int(x)
    def moment(row):return datetime.strptime(row['timestamp'],'%Y/%m/%d %H:%M:%S.%f')
    secs=(moment(r)-moment(rows[0][0])).total_seconds()
    xml=ET.fromstring(read('03_ecc_rows.xml')).find('gpu')
    dram={}
    for period in ['volatile','aggregate']:
        for kind in ['dram_correctable','dram_uncorrectable']:
            val=xml.findtext(f'ecc_errors/{period}/{kind}')
            require(val is not None,'Missing ECC field')
            dram[period+'_'+kind]={'raw':val,'numeric':number(val)}
    hist={k:number(fromrow('histogram.'+k)) for k in ('max','high','partial','low','none')}
    total=sum(hist.values()) if None not in hist.values() else None
    share=round(100*hist['max']/total,2) if total else None
    trace=[{'file':fn,'timestamp':a['timestamp'],'UE':number(a['remapped_rows.uncorrectable']),'CE':number(a['remapped_rows.correctable']),'pending':a['remapped_rows.pending'],'failed':a['remapped_rows.failure']} for a,fn in rows]
    changed=sorted(k for k in r if k!='timestamp' and any(a.get(k)!=r[k] for a,fn in rows))
    txt=read('01_ecc_rows.txt').splitlines()
    def line(key):
        found=next(((i,l) for i,l in enumerate(txt,1) if l.strip().split(':')[0].strip()==key and i>42),None)
        require(found is not None,'Missing original field '+key)
        return {'file':'01_ecc_rows.txt','line':found[0],'text':found[1].strip()}
    summary={'case':'WS-01','model':r['name'],'active_UE_rows':number(fromrow('uncorrectable')),'active_CE_rows':number(fromrow('correctable')),'inactive_UE_rows':number(fromrow('uncorrectable_inactive')),'inactive_CE_rows':number(fromrow('correctable_inactive')),'remap_pending':fromrow('pending'),'remap_failure':fromrow('failure'),'recovery_action':r['gpu_recovery_action'],'source':'08_later.csv | remapped_rows, gpu_recovery_action','first_capture':[line(k) for k in ('Uncorrectable Error','Pending','Remapping Failure Occurred')]}
    require(summary['active_UE_rows'] is not None,'No measured active UE value')
    summary['meaning']='These are row counts, not counts of individual errors. No recovery request is not a health certificate.'
    return {'summary':summary,
            'ecc':{'current':r['ecc.mode.current'],'next_boot':r['ecc.mode.pending'],'dram':dram,'interpretation':('Unavailable ECC counters cannot establish the presence or absence of errors. Preserve the current production configuration.' if any(d['numeric'] is None for d in dram.values()) else 'Report the available values with their observation periods.'),'source':'03_ecc_rows.xml | gpu/ecc_errors and 08_later.csv | ecc.mode'},
            'history':{'elapsed_seconds':secs,'zone':'CET','count':len(trace),'changed_fields':changed,'samples':trace,'source':'05_sample_01.csv to 05_sample_05.csv and 08_later.csv'},
            'reserves':{'banks':hist,'total':total,'max_share_pct':share,'source':'08_later.csv | remapped_rows.histogram.*','unit':'share of banks reporting Max. High is a reserve category. Neither category measures useful life or bank usage.'},
            'integrity':{'files_checked':len(manifest),'status':'matched','source':'capture.json and capture_later.json'}}
def write(name,obj):
    tmp=OUT/(name+'.new')
    tmp.write_text(obj,encoding='utf8')
    tmp.replace(OUT/name)
def main():
    allowed=['summary','history','ecc','reserves','report']
    require(len(sys.argv)>=2 and sys.argv[1] in allowed,'Use ig summary, history, ecc, reserves or report')
    choice=sys.argv[1]
    result=measure()
    OUT.mkdir(exist_ok=True,parents=True)
    trail=OUT/'observations.jsonl'
    before=[json.loads(line)['tool'] for line in trail.read_text(encoding='utf8').splitlines()] if trail.exists() else []
    if choice=='report':
        required={'summary','history','ecc','reserves'}
        require(required.issubset(set(before)),'Inspect the following sources first: '+', '.join(sorted(required-set(before))))
        require(len(sys.argv)==3 and sys.argv[2] in ['review','escalate','insufficient'],'Select one: ig report review, ig report escalate or ig report insufficient')
        note={'review':'Keep this baseline. Compare it with the next dated export during routine maintenance.',
              'escalate':'Ask the operator to examine the reported change before scheduling any service.',
              'insufficient':'Request an older dated capture and the workload symptoms from the operator.'}[sys.argv[2]]
        s=result['summary']; e=result['ecc']; h=result['history']; b=result['reserves']
        require(len(h['samples'])==6,'Incomplete history')
        require(h['samples'][0]['UE']==int(s['first_capture'][0]['text'].split(':')[-1]),'Text and CSV disagree')
        require(all(v['numeric'] is None for v in e['dram'].values() if v['raw']=='N/A'),'Invalid conversion of missing data')
        result['decision']={'agent_choice':sys.argv[2],'suggested_step':note,'authority':'Operator only','observations':before}
        result['scope']='Offline export of a single GPU. No service request was issued.'
        result['created_utc']=datetime.now(timezone.utc).isoformat()
        view=['# The Innocent GPU | WS-01','', 'Operator decision required. No action has been sent to production.', '',
              'Agent recommendation: '+sys.argv[2], 'Next step: '+note,'',
              f"Active UE-class row remaps: {s['active_UE_rows']}  |  Pending: {s['remap_pending']}  |  Failure: {s['remap_failure']}",
              f"Driver recovery action: {s['recovery_action']}  |  Source: {s['source']}",
              f"ECC: {e['current']}  |  Volatile DRAM UE: {e['dram']['volatile_dram_uncorrectable']['raw']}  |  Aggregate DRAM UE: {e['dram']['aggregate_dram_uncorrectable']['raw']}",
              e['source'],f"Samples: {h['count']} over {h['elapsed_seconds']} s. Changed fields: {h['changed_fields'] or 'none'}.",h['source'],
              f"Banks in Max: {b['banks']['max']} / {b['total']} ({b['max_share_pct']}%). High: {b['banks']['high']}.",b['source'],'',
              'No estimate of service life. N/A denotes unavailable data. Row counts do not date or count individual errors.',
              'Original excerpt: 01_ecc_rows.txt, lines 42-54. This observation window cannot establish multi-year reliability.',
              'Escalate a rising remap count, failed remap or new recovery request to an operator. Leave ECC unchanged.']
        write('report.md','\n'.join(view)+'\n')
        write('report.json',json.dumps(result,indent=2,ensure_ascii=True)+'\n')
        response={'saved':['out/report.json','out/report.md'],'recommendation':sys.argv[2],'authority':'operator only','checks':result['integrity'],'required_evidence':{'rows':s['active_UE_rows'],'pending':s['remap_pending'],'failed':s['remap_failure'],'sample_count':h['count'],'seconds':h['elapsed_seconds'],'changed_fields':h['changed_fields'],'ecc':e['current'],'meaning':e['interpretation'],'max':b['banks']['max'],'high':b['banks']['high'],'total':b['total'],'max_share':b['max_share_pct']},'next_step':note}
    else:response=result[choice]
    with trail.open('a',encoding='utf-8') as f:f.write(json.dumps({'at':datetime.now(timezone.utc).isoformat(),'tool':choice})+'\n')
    print(json.dumps(response,ensure_ascii=True))
if __name__=='__main__':
    try:main()
    except Exception as exc:sys.exit('REVIEW STOPPED | '+str(exc))
