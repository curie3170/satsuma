from pathlib import Path
import json,csv,datetime
P=Path(__file__).resolve().parent;cases=json.loads((P/'cases.json').read_text());rows=[];final={'SAT','UNSAT','TIMEOUT'}
for j,item in enumerate(cases):
 row=dict(task_id=j,case_index=item['case_index'],case=item['case']['case_id'],baseline_seconds=item['baseline_seconds'])
 for role in ['current_legacy','current_mapped','legacy_ddp_legacy','legacy_ddp_mapped']:
  f=Path(item['mapped_source']) if role=='current_mapped' else P/'results'/role/str(j)/'summary.json'
  status='PENDING';seconds=None;verified=None
  if f.exists():
   d=json.loads(f.read_text());status=d['status'];seconds=d.get('solver_seconds');verified=d.get('sat_model_verified')
   if status=='SAT' and not verified:status='INVALID_RESULT'
  row[role+'_status']=status;row[role+'_solver_seconds']=seconds;row[role+'_source']=str(f)
 guide=P/'guides/legacy_ddp'/str(j)/'summary.json'
 if guide.exists():
  d=json.loads(guide.read_text());comparison=d.get('hint_comparison',{});row['legacy_ddp_guide_status']=d['status'];row['phase_differences']=comparison.get('phase_differences');row['top50_overlap']=comparison.get('top50_overlap');row['guide_error']=d.get('error')
 else:row.update(legacy_ddp_guide_status='PENDING',phase_differences=None,top50_overlap=None,guide_error=None)
 rows.append(row)
with (P/'comparison.csv').open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
report=dict(timestamp=datetime.datetime.now().isoformat(),selection='Diagnostic SAT subset where baseline solved and current mapped Ours timed out; not representative performance estimate',timing='Solver seconds shown separately from GPU timing to isolate search changes. Original DDP load timer includes spawn/imports; optimized GPU load timer does not.',rows=rows)
(P/'comparison.json').write_text(json.dumps(report,indent=2));print(json.dumps(rows,indent=2))

roles=['current_legacy','current_mapped','legacy_ddp_legacy','legacy_ddp_mapped']
def cell(row,role):
 status=row[role+'_status'];value=row[role+'_solver_seconds']
 return f'{value:.2f}' if status in ('SAT','UNSAT') and value is not None else ('TO' if status=='TIMEOUT' else status)
lines=['Solver-only seconds; TO = 5000-second timeout. GPU preparation is stored separately.',
       'Diagnostic subset selected for baseline SAT and optimized-mapped timeout; not a representative benchmark.',
       '| Instance | Baseline | Optimized/no-map | Optimized/mapped | OriginalDDP/no-map | OriginalDDP/mapped |',
       '|---|---:|---:|---:|---:|---:|']
for row in rows:
 name=row['case'].split('-',1)[1]
 lines.append('| '+name+' | '+f"{row['baseline_seconds']:.2f}"+' | '+' | '.join(cell(row,role) for role in roles)+' |')
complete=all(row[role+'_status'] in final for row in rows for role in roles)
lines.append('All four combinations finished: '+str(complete))
table='\n'.join(lines)+'\n';(P/'comparison_table.txt').write_text(table);print(table)
