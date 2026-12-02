"""One Satsuma residual, shared baseline and guided Kissat403 solve. No Slurm submission."""
import argparse,subprocess,time,json,hashlib,sys,os
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--satsuma',type=Path,required=True);p.add_argument('--plain',type=Path,required=True);p.add_argument('--guided-solver',type=Path,required=True);p.add_argument('--cnf',type=Path,required=True);p.add_argument('--pipeline',type=Path,required=True,help='Directory containing force_ddp4.py and remote_code/');p.add_argument('--out',type=Path,required=True);p.add_argument('--seed',type=int,default=42);p.add_argument('--timeout',type=int,default=5010);p.add_argument('--prep-timeout',type=int,default=7200);a=p.parse_args()
for name in ['satsuma','plain','guided_solver','cnf','pipeline','out']:setattr(a,name,getattr(a,name).resolve())
a.out.mkdir(parents=True,exist_ok=True)
if (a.out/'summary.json').exists():raise SystemExit('Completed result exists. Use a fresh output directory.')
cpus=sorted(os.sched_getaffinity(0));solver_cpus=cpus[:1];prepare_cpus=cpus[:4]
if len(prepare_cpus)<4:raise SystemExit('Allocate four preparation CPU cores (solving uses only one).')
def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def stage(name,cmd,limit,preparation=False):
 env=dict(os.environ,OMP_NUM_THREADS='4' if preparation else '1',MKL_NUM_THREADS='4' if preparation else '1',OPENBLAS_NUM_THREADS='4' if preparation else '1')
 def pin():os.sched_setaffinity(0,prepare_cpus if preparation else solver_cpus)
 start=time.monotonic()
 with (a.out/(name+'.out')).open('w') as o,(a.out/(name+'.err')).open('w') as e:q=subprocess.run(['timeout','--kill-after=5s',str(limit)+'s',*map(str,cmd)],stdout=o,stderr=e,env=env,preexec_fn=pin)
 d={'command':list(map(str,cmd)),'exit_code':q.returncode,'wall_seconds':time.monotonic()-start,'cpu_affinity':prepare_cpus if preparation else solver_cpus};(a.out/(name+'.json')).write_text(json.dumps(d,indent=2)+'\n');return d
start=time.monotonic();res=a.out/'satsuma.cnf';prep=stage('satsuma',[a.satsuma,'fix',a.cnf,'--silent','--full-skip-limit','100000000','--add-reduced-as-unit','--bsr','--proof-file',a.out/'satsuma.bsr','--out-file',res],a.timeout)
if prep['exit_code'] not in (0,10,20) or not res.exists():raise SystemExit('Satsuma preprocessing failed; see satsuma.json')
terminal=False;header=None
with res.open() as f:
 for line in f:
  if line.startswith('p cnf '):header=list(map(int,line.split()[2:4]));terminal=0 in header
  elif line.strip()=='0':terminal=True;break
if header is None:raise SystemExit('No residual CNF header')
guidance=[];n=a.cnf.stem;work=a.out/'guidance'/n;work.mkdir(parents=True,exist_ok=True);original=work/(n+'.cnf');original.symlink_to(res);converted=work/(n+'_3SAT.cnf');code=a.pipeline/'remote_code';phase=work/(n+'_confidence_phase_mean.txt');rank=work/'saliency_decision_mean_normed.txt'
if not terminal:
 commands=[('convert',[sys.executable,code/'utils/to_3SAT.py','--input_cnf',original,'--output_cnf',converted]),('parse',[sys.executable,code/'utils/parse_pt.py','--cnf_file',converted,'--original_cnf_file',original,'--n_SAT','3']),('ddp4',[sys.executable,a.pipeline/'force_ddp4.py','--n_SAT','3','--T','1.0','--lr','0.5','--target_batch','3000','--epochs','10','--clauses_file',converted.with_suffix('.pt'),'--result_dir',work,'--gpu_size','0','--bf16','False','--instance_name',n]),('phase_mean',[sys.executable,code/'utils/gen_100_sols_multithread.py','--mode','mean','--result_dir',work,'--instance_name',n]),('vsids_norm',[sys.executable,code/'utils/generate_saliency_phase_decision_files_normed.py',original,'--input',work/(n+'_gpu_result.pt'),'--mode','mean'])]
 for name,cmd in commands:
  d=stage(name,cmd,a.prep_timeout,True);guidance.append(d)
  if d['exit_code']!=0:raise SystemExit('Guidance stage failed: '+name)
results={}
for name,binary in [('baseline',a.plain),('mapped',a.guided_solver)]:
 cmd=[binary]
 if name=='mapped' and not terminal:cmd+=['--init-phase-file='+str(phase),'--decision-file='+str(rank)]
 cmd += [res,'--seed='+str(a.seed)];d=stage(name,cmd,a.timeout);d.update(status={10:'SAT',20:'UNSAT',124:'TIMEOUT'}.get(d['exit_code'],'ERROR'),binary_sha256=digest(binary));results[name]=d
record={'input':str(a.cnf),'input_sha256':digest(a.cnf),'residual_sha256':digest(res),'guided':not terminal,'satsuma_preprocessing':prep,'guidance_stages':guidance,'seed':a.seed,'solver_results':results,'actual_total_wall_seconds':time.monotonic()-start,'timing_note':'Per-solver wall excludes Satsuma preprocessing/GPU guidance. actual_total runs both variants sequentially and is not one solver end-to-end time. SAT model verification is a separate required check.'};(a.out/'summary.json').write_text(json.dumps(record,indent=2)+'\n');print(json.dumps(record,indent=2))
