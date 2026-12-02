#!/usr/bin/env python3
"""Read-only resource observer. Full job cgroup RAM peak and sampled NVML VRAM.
GPU sampled maxima are lower bounds for spikes shorter than the 200ms interval.
CPU cgroup peak includes anonymous memory, file cache, and charged kernel memory.
"""
import argparse,os,json,time,subprocess,threading,signal
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--stop-file',type=Path,required=True);a=p.parse_args();a.output.parent.mkdir(parents=True,exist_ok=True)
job=os.environ.get('SLURM_JOB_ID','unknown');started=time.time();lock=threading.Lock();quit_event=threading.Event()
report=dict(job_id=job,array_job_id=os.environ.get('SLURM_ARRAY_JOB_ID'),task_id=os.environ.get('SLURM_ARRAY_TASK_ID'),host=os.uname().nodename,started_unix=started,interval_ms=200,gpu_peak_mib_by_uuid={},gpu_baseline_mib_by_uuid={},gpu_peak_concurrent_sum_mib=None,gpu_samples=0,host_cgroup_peak_bytes=None,host_sampled_current_peak_bytes=None,host_sampled_anonymous_peak_bytes=None,errors=[],definitions=dict(cpu='Full job cgroup charged memory peak, includes file cache; not just solver RSS.',gpu='NVML device memory.used, includes context/NCCL/allocator caches; sampled every 200ms, all GPUs on exclusive allocated node.',gpu_sum='Maximum sum within one complete multi-GPU query sweep; not sum of per-device maxima.'))
for line in Path('/proc/meminfo').read_text().splitlines():
 if line.startswith('MemTotal:'):report['node_memtotal_bytes']=int(line.split()[1])*1024
cgroup=None;version=None
for line in Path('/proc/self/cgroup').read_text().splitlines():
 _,controllers,path=line.split(':',2);parts=Path(path).parts
 index=next((i for i,x in enumerate(parts) if x in ['job_'+job,'job-'+job] or x.startswith('job_'+job+'.')),None)
 if index is None:continue
 rel=Path(*parts[:index+1]);candidate=Path('/sys/fs/cgroup')/str(rel).lstrip('/')
 if (candidate/'memory.current').exists():cgroup=candidate;version=2;break
 candidate=Path('/sys/fs/cgroup/memory')/str(rel).lstrip('/')
 if (candidate/'memory.usage_in_bytes').exists():cgroup=candidate;version=1;break
report['host_cgroup_path']=str(cgroup) if cgroup else None;report['host_cgroup_version']=version
report.update(host_workload_pss_peak_bytes=None,host_workload_rss_peak_bytes=None,host_workload_samples=0,host_workload_max_processes=0,host_workload_pss_unreadable=0)
report['definitions']['cpu_workload']='Sampled simultaneous PSS sum across user processes in non-batch/non-extern Slurm compute-step cgroups. Excludes unreferenced container image page cache; PSS apportions shared resident pages. 200ms target interval.'
if cgroup is None:report['errors'].append('Full job memory cgroup not accessible. Do not substitute batch-step-only memory; use labeled Slurm MaxRSS fallback.')
def readint(path):
 try:return int(path.read_text().strip())
 except (OSError,ValueError):return None
def workload_sample():
 if not cgroup:return
 pids=set()
 try:
  for f in cgroup.rglob('cgroup.procs'):
   parts=f.relative_to(cgroup).parts
   if not any(x.startswith('step_') and x not in ['step_batch','step_extern'] for x in parts):continue
   try:pids.update(int(x) for x in f.read_text().split())
   except OSError:continue
 except OSError:return
 pss=rss=readable=unreadable=0
 for pid in pids:
  try:
   fields={}
   for line in Path(f'/proc/{pid}/smaps_rollup').read_text().splitlines():
    if line.startswith(('Pss:','Rss:')):key,value,*_=line.split();fields[key[:-1]]=int(value)*1024
   if 'Pss' in fields:pss+=fields['Pss'];rss+=fields.get('Rss',0);readable+=1
  except PermissionError:unreadable+=1
  except (OSError,ValueError):continue
 with lock:
  report['host_workload_pss_unreadable']=max(report['host_workload_pss_unreadable'],unreadable)
  if readable:
   report['host_workload_pss_peak_bytes']=max(report['host_workload_pss_peak_bytes'] or 0,pss)
   report['host_workload_rss_peak_bytes']=max(report['host_workload_rss_peak_bytes'] or 0,rss)
   report['host_workload_samples']+=1;report['host_workload_max_processes']=max(report['host_workload_max_processes'],readable)

def host_sample():
 if not cgroup:return
 current=readint(cgroup/('memory.current' if version==2 else 'memory.usage_in_bytes'));peak=readint(cgroup/('memory.peak' if version==2 else 'memory.max_usage_in_bytes'))
 with lock:
  for key,val in [('host_cgroup_peak_bytes',peak),('host_sampled_current_peak_bytes',current)]:
   if val is not None:report[key]=max(report[key] or 0,val)
 try:
  values=dict(l.split() for l in (cgroup/'memory.stat').read_text().splitlines());anon=int(values.get('anon',values.get('total_rss','0')))
  with lock:report['host_sampled_anonymous_peak_bytes']=max(report['host_sampled_anonymous_peak_bytes'] or 0,anon)
 except (OSError,ValueError):pass
try:
 initial=subprocess.run(['nvidia-smi','--query-gpu=uuid,memory.used','--format=csv,noheader,nounits'],capture_output=True,text=True,timeout=20)
 for line in initial.stdout.splitlines():
  parts=[s.strip() for s in line.split(',')]
  if len(parts)==2:
   try:report['gpu_baseline_mib_by_uuid'][parts[0]]=float(parts[1])
   except ValueError:pass
except Exception as exc:report['errors'].append('NVML initial query: '+str(exc))
expected=set(report['gpu_baseline_mib_by_uuid']);nv=None
try:nv=subprocess.Popen(['nvidia-smi','--query-gpu=uuid,memory.used','--format=csv,noheader,nounits','-lms','200'],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,bufsize=1)
except OSError as exc:report['errors'].append('NVML stream: '+str(exc))
def gpu_reader():
 sweep={}
 if nv is None:return
 for line in nv.stdout:
  parts=[s.strip() for s in line.split(',')]
  if len(parts)!=2:continue
  try:uuid=parts[0];used=float(parts[1])
  except ValueError:continue
  with lock:
   peaks=report['gpu_peak_mib_by_uuid'];peaks[uuid]=max(peaks.get(uuid,0),used);sweep[uuid]=used
   if expected and expected.issubset(sweep):
    total=sum(sweep[x] for x in expected);report['gpu_peak_concurrent_sum_mib']=max(report['gpu_peak_concurrent_sum_mib'] or 0,total);report['gpu_samples']+=1;sweep.clear()
thread=threading.Thread(target=gpu_reader,daemon=True);thread.start()
def save(final=False):
 host_sample()
 with lock:
  report['updated_unix']=time.time();report['final']=final;payload=json.dumps(report,indent=2)
 temp=a.output.with_suffix('.tmp');temp.write_text(payload);temp.replace(a.output)
def request_stop(*_):quit_event.set()
signal.signal(signal.SIGTERM,request_stop);signal.signal(signal.SIGINT,request_stop)
last=0
try:
 while not quit_event.is_set() and not a.stop_file.exists():
  host_sample();workload_sample()
  if time.monotonic()-last>=2:save();last=time.monotonic()
  quit_event.wait(.2)
finally:
 if nv is not None and nv.poll() is None:
  nv.terminate()
  try:nv.wait(timeout=3)
  except subprocess.TimeoutExpired:nv.kill();nv.wait()
 thread.join(timeout=1);save(final=True)
