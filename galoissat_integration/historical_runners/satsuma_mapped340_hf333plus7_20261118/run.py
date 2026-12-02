#!/usr/bin/env python3
"""Diagnostic Satsuma residual -> unchanged remote DDP guidance -> original fork.
No cluster submission is performed by this program. Mapped403 expansion.
"""
import argparse,datetime,fcntl,hashlib,json,os,signal,subprocess,sys,time
from pathlib import Path
D=Path(__file__).resolve().parent
CONFIG=json.loads((D/'configuration.json').read_text())
R=Path(CONFIG['repo']); G=Path(CONFIG['ddp_pipeline']); CODE=G/'remote_code'

def digest(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(8*1024*1024),b''):h.update(b)
 return h.hexdigest()
def save(p,data):
 p.parent.mkdir(parents=True,exist_ok=True);tmp=p.with_suffix('.part');tmp.write_text(json.dumps(data,indent=2)+'\n');tmp.replace(p)
def header(p):
 with Path(p).open() as f:
  for line in f:
   if line.startswith('p cnf '):return tuple(map(int,line.split()[2:4]))
 raise ValueError('Missing CNF header')
class WalltimeCheckpoint(Exception): pass

def stage(out,name,command,cpus,limit,threads=1):
 # A completed stage is durable across requeue. Only this frozen experiment writes here.
 prior=out/(name+'.json')
 if prior.exists():
  cached=json.loads(prior.read_text())
  if cached.get('exit_code')==0:return cached
 deadline=float(os.environ.get('SATS_BATCH_END_EPOCH','inf'))
 if deadline-time.time()<float(limit)+60:
  save(out/'checkpoint.json',dict(stage=name,remaining=deadline-time.time(),required=limit))
  raise WalltimeCheckpoint(name)

 env=dict(os.environ,OMP_NUM_THREADS=str(threads),MKL_NUM_THREADS=str(threads),OPENBLAS_NUM_THREADS=str(threads),NUMEXPR_NUM_THREADS=str(threads));start=time.monotonic()
 def pin():os.sched_setaffinity(0,set(cpus))
 cmd=['timeout','--kill-after=5s',str(limit)+'s',*map(str,command)]
 usage=None
 with (out/(name+'.out')).open('w') as stdout,(out/(name+'.err')).open('w') as stderr:
  proc=subprocess.Popen(cmd,cwd=CODE,stdout=stdout,stderr=stderr,env=env,preexec_fn=pin,start_new_session=True)
  try:
   _,wait_status,usage=os.wait4(proc.pid,0)
   rc=os.waitstatus_to_exitcode(wait_status);proc.returncode=rc
  except BaseException:
   os.killpg(proc.pid,signal.SIGTERM)
   try:proc.wait(timeout=5)
   except subprocess.TimeoutExpired:os.killpg(proc.pid,signal.SIGKILL);proc.wait()
   raise
 rec=dict(name=name,command=cmd,wall_seconds=time.monotonic()-start,exit_code=rc,cpu_affinity=cpus,threads=threads,timing_implementation='Python monotonic + POSIX wait4; no external time dependency')
 if usage:rec.update(cpu_user_seconds=usage.ru_utime,cpu_system_seconds=usage.ru_stime,peak_cpu_rss_kib=usage.ru_maxrss)
 save(out/(name+'.json'),rec);return rec

def plan(c,out):
 n=c['case_id'];res=out/'satsuma.cnf';work=out/'guidance'/n;original=work/(n+'.cnf');converted=work/(n+'_3SAT.cnf');gpu=work/(n+'_gpu_result.pt');phase=work/(n+'_confidence_phase_mean.txt');decision=work/'saliency_decision_mean_normed.txt'
 commands=[('satsuma',[CONFIG['satsuma_binary'],'fix',R/c['cnf'],'--silent','--full-skip-limit','100000000','--add-reduced-as-unit','--bsr','--proof-file',out/'satsuma.bsr','--out-file',res])]
 commands.extend([
 ('to_3sat',[sys.executable,CODE/'utils/to_3SAT.py','--input_cnf',original,'--output_cnf',converted]),
 ('parse_pt',[sys.executable,CODE/'utils/parse_pt.py','--cnf_file',converted,'--original_cnf_file',original,'--n_SAT','3']),
 ('gpu_ddp4',[sys.executable,G/'force_ddp4.py','--n_SAT','3','--T','1.0','--lr','0.5','--target_batch','3000','--epochs','10','--clauses_file',converted.with_suffix('.pt'),'--result_dir',work,'--gpu_size','0','--bf16','False','--instance_name',n]),
 ('phase_mean',[sys.executable,CODE/'utils/gen_100_sols_multithread.py','--mode','mean','--result_dir',work,'--instance_name',n]),
 ('vsids_norm',[sys.executable,CODE/'utils/generate_saliency_phase_decision_files_normed.py',original,'--input',gpu,'--mode','mean']),
 ('baseline',[CONFIG['plain_binary'],res,'--seed=42']),
 ('ours',[CONFIG['ours_binary'],'--init-phase-file='+str(phase),'--decision-file='+str(decision),res,'--seed=42'])])
 return commands,work,original,phase,decision

def main():
 p=argparse.ArgumentParser();p.add_argument('case',type=int,help='Diagnostic index0..11');p.add_argument('--dry-run',action='store_true');p.add_argument('--mode',choices=['preprocess','baseline','ours','both'],default='both');p.add_argument('--gpu-smoke',action='store_true');p.add_argument('--smoke',action='store_true',help='Only Satsuma and two CPU baselines on a tiny fixture; never runs GPU');args=p.parse_args()
 cases=json.loads((D/'cases.json').read_text());c=cases[args.case]
 if args.smoke or args.gpu_smoke:
  fixture='gpu_smoke' if args.gpu_smoke else 'tiny_smoke_v2'
  c=dict(c,case_id=fixture,cnf=str(D/(fixture+'.cnf')),sha256=digest(D/(fixture+'.cnf')),expected='SAT')
 out=D/('gpu_smoke_results' if args.gpu_smoke else 'smoke_results' if args.smoke else 'results')/c['case_id'];commands,work,original,phase,decision=plan(c,out)
 if args.dry_run:
  print(json.dumps({'case':c,'solver_input':str(out/'satsuma.cnf'),'guidance_input':str(original),'commands':[(n,list(map(str,cmd))) for n,cmd in commands]},indent=2));return
 out.mkdir(parents=True,exist_ok=True);lock=(out/'case.lock').open('w');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 for path,expected in ([] if args.smoke else CONFIG['source_sha256'].items()):assert digest(path)==expected,'Guidance source changed: '+path
 for name,binary in [('satsuma',CONFIG['satsuma_binary']),('plain',CONFIG['plain_binary']),('ours',CONFIG['ours_binary'])]:assert digest(binary)==CONFIG['binary_sha256'][name],name+' binary changed'
 assert digest(R/c['cnf'])==c['sha256'],'Original input changed'
 available=sorted(os.sched_getaffinity(0));solver_cpu=available[:1];init_cpu=available[:4]
 if args.mode in ('ours','both') and not args.smoke and len(init_cpu)<4:raise ValueError('Allocate4 preparation CPUs; solver is pinned to1')
 if not args.smoke and ('Neoverse-V2' not in subprocess.check_output(['lscpu'],text=True)):raise ValueError('Expected Neoverse-V2 CPU')
 summary={'case':c,'job_id':os.environ.get('SLURM_JOB_ID'),'hostname':os.uname().nodename,'stages':[],'solver_only_comparison':True,'guidance_pipeline':'unchanged remote Python conversion/export and original DDP4','mapping':'mapped403 external DIMACS -> internal variable and sign; target/best + VSIDS norm','created':datetime.datetime.now().astimezone().isoformat()}
 # Shared immutable residual ensures both variants see exactly the same bytes.
 prepfile=out/'preprocessing.json';res=out/'satsuma.cnf'
 if prepfile.exists():
  prep=json.loads(prepfile.read_text());assert digest(res)==prep['residual_sha256'];assert prep['input_sha256']==c['sha256']
 else:
  rec=stage(out,*commands[0],solver_cpu,5010);assert rec['exit_code'] in (0,10,20) and res.exists(),rec
  prep=dict(input_sha256=c['sha256'],residual_sha256=digest(res),header=header(res),stage=rec);save(prepfile,prep)
 summary['preprocessing']=prep
 if args.mode=='preprocess':save(out/'summary.json',summary);return
 variables,clauses=prep['header'];trivial=(variables==0 or clauses==0)
 # Check an explicit empty clause too: terminal residuals require no gradient run.
 if not trivial:
  with res.open() as f:trivial=any(line.strip()=='0' for line in f if not line.startswith(('c','p')))
 need_guidance=args.mode in ('ours','both') and not args.smoke and not trivial
 if need_guidance:
  work.mkdir(parents=True,exist_ok=True)
  if original.is_symlink():assert original.resolve()==res.resolve()
  elif original.exists():raise ValueError('Unexpected copied guidance input')
  else:original.symlink_to(res)
  assert digest(original)==prep['residual_sha256']
  hint_record=out/'guidance.json'
  if hint_record.exists():
   guidance=json.loads(hint_record.read_text());assert guidance['residual_sha256']==digest(res);assert guidance['phase_sha256']==digest(phase);assert guidance['decision_sha256']==digest(decision)
  else:
   prep_start=time.monotonic();records=[]
   for name,cmd in commands[1:6]:
    remaining=7200-(time.monotonic()-prep_start)
    if remaining<=0:raise TimeoutError('Guidance preparation exceeded7200s')
    rec=stage(out,name,cmd,init_cpu,remaining,threads=4);records.append(rec);assert rec['exit_code']==0,rec
    if name=='phase_mean' and not phase.is_file():raise RuntimeError('Phase exporter did not create expected confidence_phase_mean file; inspect phase_mean.err')
   assert phase.is_file() and decision.is_file()
   guidance=dict(residual_sha256=digest(res),phase_sha256=digest(phase),decision_sha256=digest(decision),generation_stages=records,phase_file=str(phase),decision_file=str(decision),degree_normalization_input=str(original))
   save(hint_record,guidance)
  summary['guidance']=guidance
 else:summary['guidance_bypassed']='terminal residual' if trivial else 'not requested'
 selected=['baseline','ours'] if args.mode=='both' else [args.mode]
 if args.smoke:selected=['baseline','ours']
 for name in selected:
  index=6 if name=='baseline' else 7;cmd=commands[index][1]
  if name=='ours' and not need_guidance:cmd=[CONFIG['ours_binary'],res,'--seed=42']
  existing=out/(name+'.json')
  if existing.exists():rec=json.loads(existing.read_text())
  else:rec=stage(out,name,cmd,solver_cpu,5010)
  status={10:'SAT',20:'UNSAT',124:'TIMEOUT'}.get(rec['exit_code'],'ERROR')
  record={'status':status,'solver_seconds':rec['wall_seconds'],'residual_sha256':digest(res),'stage':rec}
  if name=='ours' and need_guidance:
   log=(out/(name+'.out')).read_text()
   record['phase_hook_applied']='init-phase: applied to target/best' in log
   record['vsids_hook_applied']='assigned 10000.0 VSIDS score to top' in log
   record['phase_parser_messages']=[line for line in log.splitlines() if 'init-phase:' in line]
   record['hint_loading_confirmed']=record['phase_hook_applied'] and record['vsids_hook_applied']
  if status=='SAT':
   verify=stage(out,name+'_verify',[sys.executable,R/'results_sc2026_50sat50unsat_20261109/verify_sat.py',R/c['cnf'],out/(name+'.out'),out/(name+'_verification.json')],solver_cpu,1800);assert verify['exit_code']==0,'SAT witness failed against original CNF'
  if status in ('SAT','UNSAT') and c['expected'] in ('SAT','UNSAT'):assert status==c['expected'],'Unexpected truth value'
  summary[name]=record;save(out/'summary.json',summary)
 assert digest(res)==prep['residual_sha256'],'Residual changed after guidance'
 if args.gpu_smoke:
  assert need_guidance,'GPU smoke must exercise guidance, not bypass it'
  assert summary['ours'].get('hint_loading_confirmed'),'GPU smoke must confirm both phase and VSIDS loading'
  assert any(x['name']=='gpu_ddp4' and x['exit_code']==0 for x in summary['guidance']['generation_stages'])
  save(D/'preflight_passed.json',{'status':'PASSED','summary':str(out/'summary.json'),'time':datetime.datetime.now().astimezone().isoformat()})
 print(json.dumps({k:summary.get(k) for k in ('baseline','ours','guidance_bypassed')},indent=2))
if __name__=='__main__':
 try:main()
 except WalltimeCheckpoint as exc:
  print('WALLTIME_CHECKPOINT',exc,flush=True);sys.exit(75)
