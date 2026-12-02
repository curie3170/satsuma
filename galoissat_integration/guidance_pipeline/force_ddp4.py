"""Launch unchanged remote DDP with original Python .pt input; bypass only main.py single-GPU branch."""
from pathlib import Path
import argparse,sys,time,json
sys.path.insert(0,str(Path(__file__).resolve().parent/'remote_code/src'))
import torch
import main as original
from n_sat_gradaccum_multigpu import launch_distributed

def main():
    p=argparse.ArgumentParser()
    for name,typ,default in [('n_SAT',int,3),('T',float,1.),('lr',float,.5),('target_batch',int,3000),('epochs',int,10),('gpu_size',int,0)]:p.add_argument('--'+name,type=typ,default=default)
    for name in ['clauses_file','result_dir','instance_name']:p.add_argument('--'+name,required=True)
    p.add_argument('--bf16',choices=['True','False'],default='False');args=p.parse_args()
    assert torch.cuda.device_count()==4,'Exactly four visible GPUs required'
    properties=[torch.cuda.get_device_properties(i) for i in range(4)]
    physical=[int(x.total_memory) for x in properties]
    detected_mb=min(physical)//1000000
    requested_mb=args.gpu_size
    if requested_mb<=0: args.gpu_size=detected_mb
    if args.gpu_size>detected_mb: raise ValueError('GPU memory budget exceeds smallest allocated GPU capacity')
    policy=dict(policy='Actual per-device memory, decimal MB; minimum across four GPUs; original preflight uses95percent and subtracts1GiB',requested_memory_mb=requested_mb,effective_memory_mb=args.gpu_size,gpus=[dict(index=i,name=x.name,total_bytes=physical[i],decimal_mb=physical[i]//1000000,mib=physical[i]//(1024**2)) for i,x in enumerate(properties)])
    print('GPU memory policy: '+json.dumps(policy),flush=True)
    (Path(args.result_dir)/'gpu_memory_policy.json').write_text(json.dumps(policy,indent=2)+'\n')
    elapsed=original.warmup_cuda_and_optim()
    print(f'  (Exclude this) CUDA warming up time: {elapsed:.6f}',flush=True)
    start=time.time();clauses=torch.load(args.clauses_file,map_location='cpu')
    const_bytes=clauses['vars'].numel()*original.DTYPE_BYTES[torch.int64]+clauses['neg_signs'].numel()*original.DTYPE_BYTES[torch.bool]
    dtype=torch.bfloat16 if args.bf16=='True' else torch.float32
    feasible=original.preflight_max_batch_kSAT(V=clauses['num_vars_converted'],C=clauses['num_clauses_converted'],k=args.n_SAT,param_dtype=dtype,avail_bytes=int(args.gpu_size*1000000*.95),const_clause_vars_bytes=const_bytes,extra_overhead=1024**3)
    per_gpu=args.target_batch//4
    batch=original.round_down_to_divisor(per_gpu,min(feasible,per_gpu));assert batch and per_gpu%batch==0
    print(f'  Maximum feasible batch size within available memory Max: {feasible}',flush=True)
    print(f'  Using gradient accumulation, Running batch size: {batch}',flush=True)
    print(f'  Forced original DDP world_size=4; accumulation_steps={max(1,args.target_batch//(batch*4))}',flush=True)
    launch_distributed(4,args,start,clauses,batch)

if __name__ == "__main__":
    main()
