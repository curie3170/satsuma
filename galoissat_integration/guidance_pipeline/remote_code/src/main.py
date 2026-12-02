from n_sat import run_gpu
from n_sat_gradaccum_multigpu import launch_distributed
import time
import torch
import math
import argparse

DTYPE_BYTES = {
    torch.bool: 1,
    torch.uint8: 1,
    torch.int8: 1,
    torch.int16: 2,
    torch.float16: 2,
    torch.bfloat16: 2,
    torch.int32: 4,
    torch.float32: 4,
    torch.int64: 8,       # == torch.long
}
A6000_BYTES = 49140 * 1000 * 1000

def round_down_to_divisor(x, y):
    if x % y == 0:
        return y
    q = (x // y) + 1         # quotient when dividing x by y
    for k in range(q, x):
        d = x // k
        if x % d == 0:
            return d

## To warm up PyTorch
def warmup_cuda_and_optim():
    start = time.time()
    for i in range(5):
        for i in range(torch.cuda.device_count()):
            device = torch.device(f"cuda:{i}")
            torch.empty(1).to(device)
            dummy_param = torch.tensor([0.0], device="cuda", requires_grad=True)
            dummy_optim = torch.optim.Adam([dummy_param])
            del dummy_param, dummy_optim
    torch.cuda.synchronize()
    return time.time() - start

def preflight_max_batch_kSAT(
    V: int,         # num_vars
    C: int,         # num_clauses
    k: int,         # 2/3/4/5
    param_dtype: torch.dtype,    # self.vars dtype 
    avail_bytes: int,            # A6000_BYTES*0.85~0.9)
    const_clause_vars_bytes: int,# clause_vars/clause_signs 
    extra_overhead: int = 2 * 1024**3, 
) -> int:
    b = DTYPE_BYTES[param_dtype]
    usable = max(avail_bytes - extra_overhead, 0)
    # - Parameter/grad/Adam: (V*B*b)
    # - Clauses (prod/comp/values_lit/r_values): (k) * (C*B*b)
    per_sample_bytes = b * ((15.0 *V) + (k)*C) + const_clause_vars_bytes
    # print(V*4/1000/1000)
    # print(C*4/1000/1000)
    # print(per_sample_bytes/1000/1000)
    if per_sample_bytes <= 0:
        return 0
    return max(int(usable // per_sample_bytes), 1)

def main(args):
    elapsed = warmup_cuda_and_optim()
    print(f"  (Exclude this) CUDA warming up time: {elapsed:.6f}")
    gpu_bytes = args.gpu_size * 1000 * 1000

    allstart = time.time()
    clauses = torch.load(args.clauses_file, map_location="cpu")
    num_vars = clauses["num_vars_converted"]
    num_clauses = clauses["num_clauses_converted"]
    const_bytes = 0
    const_bytes += clauses["vars"].numel() * DTYPE_BYTES[torch.int64]        
    const_bytes += clauses["neg_signs"].numel() * DTYPE_BYTES[torch.bool]
    if args.bf16 == 'True':
        max_batch = preflight_max_batch_kSAT(
            V= num_vars, C=num_clauses, k=args.n_SAT, param_dtype = torch.bfloat16,
            avail_bytes=int(gpu_bytes * 0.95),
            const_clause_vars_bytes=const_bytes,
            extra_overhead=1*1024**3, 
        )
    else:
        max_batch = preflight_max_batch_kSAT(
            V= num_vars, C=num_clauses, k=args.n_SAT, param_dtype = torch.float32,
            avail_bytes=int(gpu_bytes * 0.95),
            const_clause_vars_bytes=const_bytes,
            extra_overhead=1*1024**3, 
        )
        

    if max_batch > args.target_batch:
        print(f"  Using Single GPU, Batch size: {args.target_batch}")
        run_gpu(args, "cuda:0", allstart, clauses)
    else:
        num_gpus = torch.cuda.device_count()
        multigpu_batch = args.target_batch // num_gpus
        print(f"  Maximum feasible batch size within available memory Max: {max_batch}")
        max_batch = round_down_to_divisor(multigpu_batch, min(max_batch, multigpu_batch))
        print(f"  Using gradient accumulation, Running batch size: {max_batch}")
        launch_distributed(num_gpus, args, allstart, clauses, max_batch)

    
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="Run the model.")
    parser.add_argument('--n_SAT', type=int, default=3, help="The fixed number of literals in a clause.")
    parser.add_argument('--lr', type=float, default=0.5, help="The learning rate.")
    parser.add_argument('--T', type=float, default=1, help="The temperature for Gumbel-Softmax.")
    parser.add_argument('--epochs', type=int, default=10, help="The number of training epochs.")
    parser.add_argument('--target_batch', type=int, default=3000, help="The batch size for training.")
    parser.add_argument('--clauses_file', type=str, default='./clauses.json', help="The path to clauses.json.")
    parser.add_argument('--result_dir', type=str, default='./3SAT', help="The directory for saving results.")
    parser.add_argument('--instance_name', type=str, default='abc', help="The name of instance.")
    parser.add_argument('--gpu_size',type=int, default=A6000_BYTES, help="GPU RAM (in MB)")
    parser.add_argument("--bf16", choices=["True", "False"], default="False")
    args_ = parser.parse_args()
    main(args_)