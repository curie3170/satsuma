import torch.optim as optim
import torch
import numpy as np
import os
import time
import csv
import torch.distributed as dist
import torch.multiprocessing as mp
from torch.nn.parallel import DistributedDataParallel as DDP
    
def setup_seed(base_seed, rank):
    seed = base_seed + rank
    torch.manual_seed(seed)
    torch.cuda.manual_seed(seed)
    np.random.seed(seed)

def compute_saliency_and_scores(model, p_vars, var_grads):
    V, B = p_vars.shape
    C, k = model.module.clause_vars.shape
    device = p_vars.device
    
    # 1. prod (1 - P_C) 
    prod = torch.ones(C, B, device=device)
    for lit in range(k):
        idx = model.module.clause_vars[:, lit]
        s = model.module.clause_signs[:, lit].view(C, 1).float()
        p_lit = p_vars.index_select(0, idx)
        comp = (1 - s) * (1 - p_lit) + s * p_lit
        prod *= comp
        del p_lit, comp 

    clause_saliency = torch.zeros(C, B, device=device)
    var_scores = torch.zeros(V, B, device=device)

    for lit in range(k):
        idx = model.module.clause_vars[:, lit]
        s = model.module.clause_signs[:, lit].view(C, 1).float()
        p_lit = p_vars.index_select(0, idx)
        
        comp_lit = (1 - s) * (1 - p_lit) + s * p_lit
        
        contribution = prod / (comp_lit + 1e-8)
        contribution *= var_grads.index_select(0, idx)

        clause_saliency += contribution

        var_scores.scatter_add_(0, idx.view(C, 1).expand(-1, B), contribution)
        
        del p_lit, comp_lit, contribution 

    var_scores.mul_(100) 

    return clause_saliency, var_scores, prod, None 

def run_multigpu(rank, world_size, args, allstart, clauses, batch_size):
    # Parse distributed environment variables
    setup_seed(42, rank)
    dist.init_process_group("nccl", rank=rank, world_size=world_size)
    device = f"cuda:{rank}"

    # clauses = {k: (v.to(device, non_blocking=True) if torch.is_tensor(v) else v) for k, v in clauses.items()}
    num_vars = clauses["num_vars_converted"]
    num_vars_original = clauses["num_vars_original"]
    num_clauses_converted = clauses["num_clauses_converted"]
    num_clauses_original = clauses["num_clauses_original"]
    if args.bf16 == 'True':
        from model_n_sat_bf16 import MaxSATNet, gumbel_softmax
        print("bf16")
    else:
        from model_n_sat import MaxSATNet, gumbel_softmax

    model = MaxSATNet(num_vars, batch = batch_size, clauses=clauses, device=device).to(device, non_blocking=True)
    model = DDP(model, device_ids=[rank])
    optimizer = optim.Adam([model.module.vars], lr=args.lr)

    accumulate_steps = max(1, args.target_batch // (batch_size * world_size))
    total_epochs = args.epochs * accumulate_steps
    accumulated_loss = 0.0
    accumulated_best_batch = 0.0
    accumulated_worst_batch = 0.0
    total_training_time = 0.0
    optimizer.zero_grad()
    load_time = time.time() - allstart
    time_log = []
    
    fw_start = time.time()
    for epoch in range(total_epochs):
        result = model(args.T)
        loss = torch.mean(-result, dim=-1) / accumulate_steps # Original
        accumulated_loss += loss.item()
        best_idx = torch.argmin(-result)
        worst_idx = torch.argmax(-result)
        accumulated_best_batch += result[best_idx]  / accumulate_steps
        accumulated_worst_batch += result[worst_idx] / accumulate_steps
        loss.backward()
        del loss
        if epoch < total_epochs - 1:
            del result

        if (epoch + 1) % accumulate_steps == 0:
            optimizer.step()
            optimizer.zero_grad()
            torch.cuda.synchronize()
            epoch_time = time.time() - fw_start
            total_training_time += epoch_time

            if rank == 0:
                print(f'  Epoch: {epoch}, Loss: {accumulated_loss:.4f} ({-accumulated_loss/num_clauses_converted*100:.2f}%), Best batch: {accumulated_best_batch/num_clauses_converted*100:.2f}%, Worst batch: {accumulated_worst_batch/num_clauses_converted*100:.2f}%')
            fw_start = time.time()
            accumulated_loss = 0.0
            accumulated_best_batch = 0.0
            accumulated_worst_batch = 0.0

    dist.barrier()

    if rank == 0:
        print(f"GPU 1) .pt file load time: {load_time:.4f}")
        print(f"GPU 2) Training time: {time.time() - load_time - allstart:.4f}")
        start = time.time()
        best_batch_idx = torch.argmax(result, dim=-1)
        worst_batch_idx = torch.argmin(result, dim=-1)
        median_val = torch.median(result)
        median_batch_idx = torch.argmin(torch.abs(result - median_val))
        zeroth_vars = model.module.vars[:, :, 0].detach().cpu()
        best_vars = model.module.vars[:, :, best_batch_idx].detach().cpu()
        worst_vars = model.module.vars[:, :, worst_batch_idx].detach().cpu()
        median_vars = model.module.vars[:, :, median_batch_idx].detach().cpu()
        os.makedirs(args.result_dir, exist_ok=True)
        result_path = os.path.join(args.result_dir, f"{args.instance_name}_gpu_result.pt")
        
        print("[*] Training finished. Analyzing Saliency at the final state...")
    model.zero_grad()
    result = model(args.T) 
    loss = torch.mean(-result, dim=-1)
    loss.backward()

    if rank == 0:
        with torch.no_grad():
            p_vars = torch.softmax(model.module.vars / args.T, dim=1)[:, 1, :]
            var_grads = model.module.vars.grad.data.abs()[:, 1, :]
            
            # Saliency compute
            clause_sal, var_scores, _, _ = compute_saliency_and_scores(model, p_vars, var_grads)
            save_data = {
                "num_vars_original": num_vars_original,
                "num_vars_converted": num_vars,
                "num_clauses_original": num_clauses_original,
                "num_clauses_converted": num_clauses_converted,
                "best": {
                    "vars": best_vars, #model.module.vars[:, :, best_batch_idx].detach().cpu(), 
                    "v_score": var_scores[:, best_batch_idx].cpu(),
                    "p_vars": p_vars[:, best_batch_idx].cpu(),
                    "c_saliency": clause_sal[:, best_batch_idx].cpu(),
                    "batch_idx": best_batch_idx.cpu()
                },
                "worst": {
                    "vars": worst_vars, #model.module.vars[:, :, worst_batch_idx].detach().cpu(), 
                    "v_score": var_scores[:, worst_batch_idx].cpu(),
                    "p_vars": p_vars[:, worst_batch_idx].cpu(),
                    "c_saliency": clause_sal[:, worst_batch_idx].cpu(),
                    "batch_idx": worst_batch_idx.cpu()
                },
                "median": {
                    "vars": median_vars,
                    "v_score": var_scores[:, median_batch_idx].cpu(),
                    "p_vars": p_vars[:, median_batch_idx].cpu(),
                    "c_saliency": clause_sal[:, median_batch_idx].cpu(),
                    "batch_idx": median_batch_idx.cpu()
                },
                "0th": {
                    "vars": zeroth_vars, #model.module.vars[:, :, worst_batch_idx].detach().cpu(),
                    "v_score": var_scores[:, 0].cpu(),
                    "p_vars": p_vars[:, 0].cpu(),
                    "c_saliency": clause_sal[:, 0].cpu(),
                    "batch_idx": 0
                },
                "aggregate": {
                    "vars": model.module.vars.mean(dim=2).detach().cpu(),
                    "v_score": var_scores.mean(dim=1).cpu(),
                    "p_vars": p_vars.mean(dim=1).cpu(),
                    "consensus": (p_vars > 0.5).float().mean(dim=1).cpu(),
                }
            }
            torch.save(save_data, result_path)
        sol_time = time.time() - start  
        print(f"GPU 3) Saving gpu result time: {sol_time:.4f}")   
    dist.barrier()
    dist.destroy_process_group()
    
def launch_distributed(world_size, args, allstart, clauses, batch_size):
    os.environ["OMP_NUM_THREADS"] = "4"
    os.environ['MASTER_ADDR'] = 'localhost'
    os.environ['MASTER_PORT'] = '12355'
    mp.spawn(run_multigpu, args=(world_size, args, allstart, clauses, batch_size), 
             nprocs=world_size, join=True)