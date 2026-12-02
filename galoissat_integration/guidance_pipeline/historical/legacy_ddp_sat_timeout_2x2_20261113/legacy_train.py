"""Adapter only: original run_all DDP training and saliency are unmodified."""
from pathlib import Path
import sys,json,time,argparse
sys.path.insert(0,str(Path(__file__).resolve().parent/'src'))
import numpy as np
import torch
import main as original_main
from n_sat_gradaccum_multigpu import launch_distributed

def main():
 folder=Path(sys.argv[1]);meta=json.loads((folder/'metadata.json').read_text())
 assert torch.cuda.device_count()==4
 warmup=original_main.warmup_cuda_and_optim()
 start=time.time();v=meta['num_vars_converted'];c=meta['num_clauses_converted'];n=meta['num_vars_original']
 clauses=dict(vars=torch.from_file(str(folder/'vars.i64'),size=c*3,dtype=torch.int64).view(c,3)+1,neg_signs=torch.from_file(str(folder/'signs.u8'),size=c*3,dtype=torch.uint8).view(c,3).bool(),num_vars_original=n,num_vars_converted=v,num_clauses_original=meta['num_clauses_original'],num_clauses_converted=c)
 feasible=original_main.preflight_max_batch_kSAT(v,c,3,torch.float32,int(24500*1000000*.95),clauses['vars'].numel()*8+clauses['neg_signs'].numel(),extra_overhead=1024**3)
 batch=original_main.round_down_to_divisor(750,min(feasible,750));assert batch and 750%batch==0
 args=argparse.Namespace(bf16='False',lr=.5,T=1.,target_batch=3000,epochs=10,result_dir=str(folder),instance_name='legacy')
 print(json.dumps(dict(policy='Original run_all DDP forced4GPU',memory_mb=24500,feasible_batch=feasible,batch=batch,accumulation_steps=3000//(batch*4),warmup_excluded_seconds=warmup)),flush=True)
 launch_distributed(4,args,start,clauses,batch)
 ddp_done=time.time();data=torch.load(folder/'legacy_gpu_result.pt',map_location='cpu',weights_only=False)
 p=data['aggregate']['p_vars'].numpy();scores=data['aggregate']['v_score'].numpy();assert len(p)==v
 degree=np.zeros(v,dtype=np.float32);degree[:n]=np.fromfile(folder/'degree.f32',dtype=np.float32,count=n)
 np.save(folder/'p_vars.npy',p);np.save(folder/'v_score.npy',scores)
 (p[:n]>=.5).astype(np.uint8).tofile(folder/'phase.u8')
 order=np.argsort(-(scores/(degree+np.float32(1e-8))));order[order<n].astype(np.int64).tofile(folder/'decision.i64')
 report=dict(gpus=4,epochs=10,seed_policy='42+rank',memory_mb=24500,feasible_batch=feasible,batch=batch,accumulation_steps=3000//(batch*4),warmup_excluded_seconds=warmup,outer_load_ddp_seconds=ddp_done-start,export_seconds=time.time()-ddp_done,total_after_explicit_warmup_seconds=time.time()-start,scope='Outer DDP timer includes child process spawn/imports; original child GPU1/GPU2/GPU3 printed timers remain in legacy_gpu.out',original_source='src/n_sat_gradaccum_multigpu.py byte-identical run_all')
 (folder/'gpu_report.json').write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)
if __name__=='__main__':main()
