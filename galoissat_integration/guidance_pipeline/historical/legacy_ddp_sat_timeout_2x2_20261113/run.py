from pathlib import Path
import json,sys,os,subprocess,time,signal,hashlib,traceback,re
P=Path(__file__).resolve().parent;R=P.parents[2]
def digest(f):return hashlib.sha256(Path(f).read_bytes()).hexdigest()
def save(path,d):
 tmp=path.with_suffix('.part');tmp.write_text(json.dumps(d,indent=2));tmp.replace(path)
def main():
 role=sys.argv[1];j=int(sys.argv[2]);row=json.loads((P/'cases.json').read_text())[j];case=row['case']
 v=json.loads((P/'validation.json').read_text());assert v['status']=='PASSED'
 for n,h in v['files'].items():assert digest(P/n)==h,n
 cores=sorted(os.sched_getaffinity(0));assert len(cores)>=4
 hardware=Path(os.environ['BENCH_HARDWARE_FILE']).read_text();assert 'Neoverse-V2' in hardware
 out=P/'guides/legacy_ddp'/str(j) if role=='generate' else P/'results'/role/str(j);out.mkdir(parents=True,exist_ok=True)
 d=dict(status='RUNNING',role=role,task_id=j,case=case,original_case_index=row['case_index'],job_id=os.environ.get('SLURM_JOB_ID'),array_job_id=os.environ.get('SLURM_ARRAY_JOB_ID'),hostname=os.uname().nodename,cpu_hardware=hardware,stages=[],solver_threads=1,initialization_cpu_affinity=cores[:4],solver_cpu_affinity=cores[:1],solver_limit_seconds=5000)
 save(out/'summary.json',d)
 def stage(name,cmd,limit,solver=False):
  cmd=[str(s) for s in cmd];start=time.monotonic();r=dict(name=name,command=cmd,limit_seconds=limit);d['stages'].append(r);save(out/'summary.json',d)
  def affinity():os.sched_setaffinity(0,cores[:1] if solver else cores[:4])
  with (out/(name+'.out')).open('w') as stdout,(out/(name+'.err')).open('w') as stderr:
   process=subprocess.Popen(cmd,stdout=stdout,stderr=stderr,start_new_session=True,preexec_fn=affinity)
   try:rc=process.wait(timeout=limit)
   except subprocess.TimeoutExpired:os.killpg(process.pid,signal.SIGKILL);process.wait();rc=124
  r.update(wall_seconds=time.monotonic()-start,exit_code=rc);save(out/'summary.json',d);return rc
 try:
  cnf=R/case['cnf'];assert digest(cnf)==case['sha256']
  if role=='generate':
   assert stage('prepare_native',[P/'bin/prepare_native',cnf,out],1800)==0
   assert stage('legacy_gpu',[sys.executable,P/'legacy_train.py',out],9000)==0
   assert stage('write_hints',[P/'bin/write_hints',out],600)==0
   d['gpu_report']=json.loads((out/'gpu_report.json').read_text())
   text=(out/'legacy_gpu.out').read_text();d['original_printed_timers_seconds']={name:float(value) for name,value in re.findall(r'GPU [123]\) ([^:\n]+): ([0-9.]+)',text)}
   d.update(status='GUIDES_READY',phase_sha256=digest(out/'phase.txt'),decision_sha256=digest(out/'decision.txt'))
   current=P/'guides/current'/str(j)
   import numpy as np
   old_phase=np.fromstring((out/'phase.txt').read_text(),dtype=np.int8,sep=' ');new_phase=np.fromstring((current/'phase.txt').read_text(),dtype=np.int8,sep=' ')
   old_rank=np.fromstring((out/'decision.txt').read_text(),dtype=np.int64,sep=' ');new_rank=np.fromstring((current/'decision.txt').read_text(),dtype=np.int64,sep=' ')
   assert len(old_phase)==len(new_phase)==case['variables'];d['hint_comparison']=dict(original_variables=len(old_phase),phase_differences=int(np.count_nonzero(old_phase!=new_phase)),top50_overlap=len(set(old_rank[:50])&set(new_rank[:50])),top50_order_identical=bool(np.array_equal(old_rank[:50],new_rank[:50])))
  else:
   kind,mode=role.rsplit('_',1);assert mode in ('mapped','legacy');guide=P/'guides'/('legacy_ddp' if kind=='legacy_ddp' else 'current')/str(j)
   if kind=='legacy_ddp':assert json.loads((guide/'summary.json').read_text())['status']=='GUIDES_READY'
   phase=guide/'phase.txt';rank=guide/'decision.txt';assert phase.stat().st_size and rank.stat().st_size
   d.update(solver_sha256=digest(P/'bin'/mode),phase_sha256=digest(phase),decision_sha256=digest(rank),guidance_source=str(guide))
   rc=stage('solver',[P/'bin'/mode,'--seed=42','--init-phase-file='+str(phase),'--decision-file='+str(rank),cnf],5000,solver=True);d['solver_seconds']=d['stages'][-1]['wall_seconds']
   text=(out/'solver.out').read_text();d.update(phase_hook_applied='init-phase: applied' in text,vsids_hook_applied='assigned 10000.0 VSIDS score to top' in text)
   if rc==124:d['status']='TIMEOUT'
   elif rc==10:
    assert stage('verify_sat',[sys.executable,R/'results_sc2026_50sat50unsat_20261109/verify_sat.py',cnf,out/'solver.out',out/'sat_validation.json'],1800)==0
    d.update(status='SAT',sat_model_verified=True)
   else:raise RuntimeError('Expected SAT or TIMEOUT, solver exited '+str(rc))
 except Exception as exc:d.update(status='ERROR',error=repr(exc));traceback.print_exc()
 save(out/'summary.json',d);print(json.dumps({k:d.get(k) for k in ['role','task_id','status','error']}),flush=True)
 return 0 if d['status'] in ('GUIDES_READY','SAT','TIMEOUT') else 1
if __name__=='__main__':sys.exit(main())
