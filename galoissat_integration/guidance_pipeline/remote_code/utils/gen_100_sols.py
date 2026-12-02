import os, io, json, time, argparse, torch, math
torch.manual_seed(42)  
@torch.no_grad()
def main(args):
    t0 = time.time()

    pt_path = os.path.join(args.result_dir, "gpu_result.pt")
    if not os.path.exists(pt_path):
        print(f"{pt_path} doesn't exist"); return

    data = torch.load(pt_path, map_location="cpu")  # CPU only
    logits = data["vars"]                           # [N, K] CPU tensor
    num_vars_ksat = int(data["num_vars_original"])
    save_k = math.ceil(num_vars_ksat * 0.02)
    # First sample: softmax(logits)
    y_soft0 = torch.softmax(logits, dim=1)
    conf0, assign0 = torch.max(y_soft0, dim=1)      # [N], [N]
    conf0   = conf0[:num_vars_ksat]
    assign0 = assign0[:num_vars_ksat]
    vals0, idx0 = torch.topk(conf0, k=conf0.numel(), largest=True, sorted=True)
    # File 0 - saved to buffer and written at once
    _write_rank_file(
        os.path.join(args.result_dir, "ranked_by_confidence_0.txt"),
        idx0[:save_k].tolist(), assign0[idx0][:save_k].tolist(), vals0[:save_k].tolist()
    )

    # File 1~100 - Gumbel softmax sampling
    for s in range(1, args.num_samples):
        y_soft, y = _gumbel_softmax_once(logits, tau=1.0, hard=False, dim=1)  # CPU
        # margin = y.select(1, 0) - y.select(1, 1)
        # margin = margin[:num_vars_ksat]
        conf, assign = torch.max(y_soft, dim=1)
        conf   = conf[:num_vars_ksat]
        assign = assign[:num_vars_ksat]
        vals, idx = torch.topk(conf, k=save_k, largest=True, sorted=True)
        vals = conf.gather(0, idx)
        _write_rank_file(
            os.path.join(args.result_dir, f"ranked_by_confidence_{s}.txt"),
            idx[:save_k].tolist(), assign[idx][:save_k].tolist(), vals[:save_k].tolist()
        )

    elapsed = time.time() - t0
    print(f"Solution time: {elapsed:.4f}s")
    
def _gumbel_softmax_once(logits, tau=1.0, hard=True, dim=1):
    g = -torch.empty_like(logits).exponential_().log()
    y = (logits + g) / tau
    y_soft = torch.softmax(y, dim=dim)
    if hard:
        idx = y_soft.argmax(dim=dim, keepdim=True)
        y_hard = torch.zeros_like(logits).scatter_(dim, idx, 1.0)
        y_soft = y_hard - y_soft.detach() + y_soft
    return y_soft, y

def _write_rank_file(path, idx_list, assign_list, conf_list):
    buf = io.StringIO()
    for i in range(len(idx_list)):
        buf.write(json.dumps({
            "confidence": float(conf_list[i]),
            "assignment": int(assign_list[i]),
            "index": int(idx_list[i])
        }) + "\n")
    with open(path, "w") as f:
        f.write(buf.getvalue())

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--num_samples", type=int, default=100)
    ap.add_argument("--result_dir", type=str, default="./3SAT")
    args = ap.parse_args()
    main(args)
