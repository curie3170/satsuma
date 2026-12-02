from pathlib import Path
import json,sys,os,fcntl,importlib.util,datetime
D=Path(__file__).resolve().parent
sp=importlib.util.spec_from_file_location('shared',D.parent/'satsuma_diagnostic12_ddp_20261117/run.py');m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m)
a=json.loads((D/'cases.json').read_text())[int(sys.argv[1])];cfg=json.loads((D/'configuration.json').read_text());c=a['case'];source=Path(a['source_directory']);res=source/'satsuma.cnf';g=a['guidance'];assert m.digest(res)==a['preprocessing']['residual_sha256'];assert m.digest(cfg['mapped'])==cfg['mapped_sha256'];assert 'Neoverse-V2' in m.subprocess.check_output(['lscpu'],text=True)
out=D/'results'/c['case_id'];out.mkdir(parents=True,exist_ok=True);lock=(out/'case.lock').open('w');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
if (out/'summary.json').exists():sys.exit(0)
cpus=sorted(os.sched_getaffinity(0))[:1]
def solve(method,cmd):
 rec=m.stage(out,method,cmd,cpus,5010);status={10:'SAT',20:'UNSAT',124:'TIMEOUT'}.get(rec['exit_code'],'ERROR');assert status!='ERROR',rec
 if status in ('SAT','UNSAT'):assert status==c['expected']
 if status=='SAT':
  v=m.stage(out,method+'_verify',[sys.executable,m.R/'results_sc2026_50sat50unsat_20261109/verify_sat.py',m.R/c['cnf'],out/(method+'.out'),out/(method+'_verification.json')],cpus,1800);assert v['exit_code']==0
 return dict(status=status,solver_seconds=rec['wall_seconds'],stage=rec)
base=a['baseline']
if not base:
 assert m.digest(cfg['plain'])==cfg['plain_sha256'];base=solve('baseline',[cfg['plain'],res,'--seed=42'])
cmd=[cfg['mapped']]
if g:
 assert m.digest(g['phase_file'])==g['phase_sha256'];assert m.digest(g['decision_file'])==g['decision_sha256'];cmd+=['--init-phase-file='+g['phase_file'],'--decision-file='+g['decision_file']]
cmd += [str(res),'--seed=42'];mapped=solve('mapped',cmd);log=(out/'mapped.out').read_text()
if g:assert 'init-phase: applied to target/best' in log and 'assigned 10000.0 VSIDS score' in log
assert m.digest(res)==a['preprocessing']['residual_sha256']
m.save(out/'summary.json',dict(case=c,baseline=base,unmapped=a['unmapped'],mapped=mapped,guidance_reused=g,guidance_bypassed='terminal residual' if not g else None,source_directory=str(source),job_id=os.environ.get('SLURM_JOB_ID'),hostname=os.uname().nodename,created=datetime.datetime.now().astimezone().isoformat(),protocol='Same cached Satsuma residual and same original DDP mean phase/VSIDSnorm; mapped403 only; no GPU regeneration'))
print(json.dumps(mapped,indent=2))
