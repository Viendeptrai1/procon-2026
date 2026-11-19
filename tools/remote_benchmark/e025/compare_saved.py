#!/usr/bin/env python3
"""Compare complete frozen baseline vs E025 on148 paired cases; no rerun."""
import argparse,csv,hashlib,json
from pathlib import Path
import sys


def main():
 ap=argparse.ArgumentParser(description=__doc__)
 ap.add_argument('--repo',type=Path,default=Path(__file__).resolve().parent/'repo')
 ap.add_argument('--baseline',type=Path,required=True)
 ap.add_argument('--candidate',type=Path,required=True)
 ap.add_argument('--out',type=Path,required=True)
 a=ap.parse_args();sys.path.insert(0,str(a.repo.resolve()))
 from src.lab.instances import batch_reference
 from src.lab.compare import check_result,check_complete,collapse_by,compare,format_comparison
 old=json.loads(a.baseline.read_text(encoding='utf8'));new=json.loads(a.candidate.read_text(encoding='utf8'))
 ref=batch_reference('case_batch_v3_seed0')
 for r in [old,new]:check_result(r);check_complete(r,ref)
 if old.get('seeds')!=[0] or new.get('seeds')!=[0]:raise ValueError('Expected seed0 on both sides')
 if old.get('label')!='joint_day' or new.get('label')!='joint_day_pw32':raise ValueError('Wrong profile pair')
 oldparams=dict(old['params']);newparams=dict(new['params'])
 if oldparams.get('partial_width',16)!=16 or newparams.get('partial_width')!=32:raise ValueError('Wrong partial widths')
 oldparams.pop('partial_width',None);newparams.pop('partial_width',None)
 if oldparams!=newparams:raise ValueError('Other parameters changed; not the planned ablation')
 cmp=compare(collapse_by(old,ref['unit_of']),collapse_by(new,ref['unit_of']),groups=ref['layer_of'])
 a.out.mkdir(parents=True,exist_ok=True)
 out=['# E025 vs frozen E024 — DEV, seed0, partial-width ablation','',
 'Full400 instances paired into148 cases; post-development screening, not promotion.',
 'Algorithm parameter change: partial_width16→32. Diagnostic bookkeeping adds overhead; time caps may alter search. Inspect capped days before claiming a width-only causal effect.',
 '',format_comparison(cmp),'','## Instance detail','']
 baseline={r['instance']:r for r in old['records']};rows=[];days=[]
 for r in new['records']:
  b=baseline[r['instance']];x=tuple(r[k] for k in ('distinct','cumulative','servings'));y=tuple(b[k] for k in ('distinct','cumulative','servings'))
  rows.append(dict(instance=r['instance'],case=ref['unit_of'][r['instance']],result='W' if x>y else 'L' if x<y else 'T',
   distinct_old=b['distinct'],distinct_new=r['distinct'],type_loss=x[:2]<y[:2],
   daily_old=b['cumulative'],daily_new=r['cumulative'],servings_old=b['servings'],servings_new=r['servings'],
   capped_old=b.get('capped_days',0),capped_new=r.get('capped_days',0),max_sec_old=b['runtime_max_day'],max_sec_new=r['runtime_max_day']))
  for d in r.get('daily_diagnostics',[]):
   initial=d.get('best_initial_score');final=d['score'];search=d['search']
   days.append(dict(instance=r['instance'],day=d['day']+1,origin=d['origin'],winning_prefix=d['winning_prefix_step'],
    initial_score=str(initial),final_score=str(final),beam_improved=initial is not None and tuple(final)>tuple(initial),
    expanded=search['expanded'],upper_pruned=search['upper_pruned'],completions=search['completions'],capped=search['capped'],seconds=d['elapsed_seconds']))
 for name,rs in [('INSTANCES.csv',rows),('DAYS.csv',days)]:
  if not rs:continue
  with (a.out/name).open('w',encoding='utf8',newline='') as f:
   w=csv.DictWriter(f,fieldnames=list(rs[0]),lineterminator='\n');w.writeheader();w.writerows(rs)
 summary=dict(comparison={k:v for k,v in cmp.items() if k!='rows'},
  baseline_sha256=hashlib.sha256(a.baseline.read_bytes()).hexdigest(),candidate_sha256=hashlib.sha256(a.candidate.read_bytes()).hexdigest(),
  instance_type_losses=sum(r['type_loss'] for r in rows),
  days=len(days),beam_improved_days=sum(d['beam_improved'] for d in days),capped_days=sum(d['capped'] for d in days))
 (a.out/'SUMMARY.json').write_text(json.dumps(summary,ensure_ascii=False,indent=1)+'\n',encoding='utf8',newline='\n')
 out+=['See INSTANCES.csv for type losses/servings/caps; DAYS.csv for source of winning plan and beam contribution.',
       f'Diagnostic days: {len(days)}; days improved over initial completions: {summary["beam_improved_days"]}; capped days: {summary["capped_days"]}.',
       'Selected actions and day-start observations remain in candidate JSON for exact simulator replay.']
 (a.out/'REPORT.md').write_text('\n'.join(out)+'\n',encoding='utf8',newline='\n')
 print('COMPARISON_WRITTEN',a.out/'REPORT.md',flush=True)


if __name__=='__main__':main()
