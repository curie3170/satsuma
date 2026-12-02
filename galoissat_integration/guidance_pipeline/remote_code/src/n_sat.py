import torch
import torch.nn.functional as F
import torch.optim as optim
import numpy as np
import os, csv
import time

def setup_seed(base_seed):
    seed = base_seed
    torch.manual_seed(seed)
    torch.cuda.manual_seed(seed)
    np.random.seed(seed)
    
def compute_saliency_and_scores(model, p_vars, var_grads):
    """
    p_vars: (V, B) - Variable probabilities
    var_grads: (V, B) - Absolute gradients of variables
    """
    V, B = p_vars.shape
    C, k = model.clause_vars.shape
    device = p_vars.device
    
    comp_matrix = []
    prod = torch.ones(C, B, device=device)
    
    # 1. Compute comp for each literal in each clause
    for lit in range(k):
        idx = model.clause_vars[:, lit]
        s = model.clause_signs[:, lit].view(C, 1).float()
        
        p_lit = p_vars.index_select(0, idx)
        # Probability of literal being False (if sign is 0 then 1-p, if sign is 1 then p)
        comp = (1 - s) * (1 - p_lit) + s * p_lit
        comp_matrix.append(comp)
        prod = prod * comp # (1 - P_C)

    # 2. Clause Saliency (S_C)
    clause_saliency = torch.zeros(C, B, device=device)
    for lit in range(k):
        idx = model.clause_vars[:, lit]
        comp_lit = comp_matrix[lit]
        grad_contrib = (prod / (comp_lit + 1e-8)) * var_grads.index_select(0, idx)
        clause_saliency += grad_contrib

    # 3. Variable Score (V_i) 
    var_scores = torch.zeros(V, B, device=device)
    for lit in range(k):
        idx = model.clause_vars[:, lit]
        comp_lit = comp_matrix[lit]
        partial_saliency = (prod / (comp_lit + 1e-8)) * var_grads.index_select(0, idx)
        var_scores.scatter_add_(0, idx.view(C, 1).expand(-1, B), partial_saliency) *100

    return clause_saliency, var_scores, prod, comp_matrix
def run_gpu(args, device, allstart, clauses):
    setup_seed(42)
    clauses = {k: (v.to(device) if torch.is_tensor(v) else v) for k, v in clauses.items()}
    num_vars = clauses["num_vars_converted"]
    num_vars_original = clauses["num_vars_original"]
    num_clauses_converted = clauses["num_clauses_converted"]
    num_clauses_original = clauses["num_clauses_original"]
    if args.bf16 == 'True':
        from model_n_sat_bf16 import MaxSATNet, gumbel_softmax
        print("bf16")
    else:
        from model_n_sat import MaxSATNet, gumbel_softmax

    model = MaxSATNet(num_vars, batch = args.target_batch, clauses=clauses, device=device).to(device)
    optimizer = optim.Adam([model.vars], lr = args.lr)
    load_time = time.time() - allstart

    for i in range(args.epochs):
        optimizer.zero_grad()
        result = model(args.T)
        loss = torch.mean(-result, dim=-1)
        best_idx = torch.argmin(-result)
        worst_idx = torch.argmax(-result)
        loss.backward()

        optimizer.step()
        print(f'  Epoch: {i}, Loss: {loss.item():.4f} ({-loss.item()/num_clauses_converted*100:.2f}%), Best batch: {result[best_idx]/num_clauses_converted*100:.2f}%, Worst batch: {result[worst_idx]/num_clauses_converted*100:.2f}%')
        del loss
        if i < args.epochs - 1:
            del result
    print(f"GPU 1) .pt file load time: {load_time:.4f}")
    print(f"GPU 2) Training time: {time.time() - load_time - allstart:.4f}")
    start=time.time()
    
    best_batch_idx = torch.argmax(result, dim=-1)
    worst_batch_idx = torch.argmin(result, dim=-1)
    median_val = torch.median(result)
    median_batch_idx = torch.argmin(torch.abs(result - median_val))
    zeroth_vars = model.vars[:, :, 0].detach().cpu()
    best_vars = model.vars[:, :, best_batch_idx].detach().cpu()
    worst_vars = model.vars[:, :, worst_batch_idx].detach().cpu()
    median_vars = model.vars[:, :, median_batch_idx].detach().cpu()
    os.makedirs(args.result_dir, exist_ok=True)
    result_path = os.path.join(args.result_dir, f"{args.instance_name}_gpu_result.pt")
    
    print("[*] Training finished. Analyzing Saliency at the final state...")
    model.zero_grad()
    result = model(args.T) 
    loss = torch.mean(-result, dim=-1)
    loss.backward()
    # Calculate Saliency 
    with torch.no_grad():
        p_vars = torch.softmax(model.vars / args.T, dim=1)[:, 1, :]
        var_grads = model.vars.grad.data.abs()[:, 1, :]
        
        clause_sal, var_scores, prod, comp_list = compute_saliency_and_scores(model, p_vars, var_grads)
        
        save_data = {
            "num_vars_original": num_vars_original,
            "num_vars_converted": num_vars,
            "num_clauses_original": num_clauses_original,
            "num_clauses_converted": num_clauses_converted,
            "best": {
                "vars": best_vars, #model.vars[:, :, best_batch_idx].detach().cpu(), 
                "v_score": var_scores[:, best_batch_idx].cpu(),
                "p_vars": p_vars[:, best_batch_idx].cpu(),
                "c_saliency": clause_sal[:, best_batch_idx].cpu(),
                "batch_idx": best_batch_idx.cpu()
            },
            "worst": {
                "vars": worst_vars, #model.vars[:, :, worst_batch_idx].detach().cpu(), 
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
                "vars": zeroth_vars,
                "v_score": var_scores[:, 0].cpu(),
                "p_vars": p_vars[:, 0].cpu(),
                "c_saliency": clause_sal[:, 0].cpu(),
                "batch_idx": 0
            },
            "aggregate": {
                "vars": model.vars.mean(dim=2).detach().cpu(),
                "v_score": var_scores.mean(dim=1).cpu(),
                "p_vars": p_vars.mean(dim=1).cpu(),
                "consensus": (p_vars > 0.5).float().mean(dim=1).cpu(),
            }
        }
        torch.save(save_data, result_path)
    sol_time = time.time() - start
    print(f"GPU 3) Saving gpu result time: {sol_time:.4f}")
