import os, io, json, time, argparse, torch, math, sys, subprocess, numpy as np
from multiprocessing import Process, Event, Queue, set_start_method
from queue import Empty as QueueEmpty

try:
    set_start_method("fork")
except RuntimeError:
    pass

BASE_SEED = 42
BIG_PRIME = 1000003

@torch.no_grad()
def main(args):
    t0 = time.time()

    pt_path = os.path.join(args.result_dir, f"{args.instance_name}_gpu_result.pt")
    if not os.path.exists(pt_path):
        print(f"[ERROR] {pt_path} doesn't exist"); return

    data = torch.load(pt_path, map_location="cpu")
    num_vars_ksat = int(data["num_vars_converted"])
    os.makedirs(args.result_dir, exist_ok=True)

    # phase_save_dir = os.path.join(args.result_dir, "init_phase_files")
    # decision_save_dir = os.path.join(args.result_dir, "decision_files")
    # os.makedirs(phase_save_dir, exist_ok=True)
    # os.makedirs(decision_save_dir, exist_ok=True)
    instance_name = args.instance_name

    if args.mode == "mean":
        # --- Mean mode: use batch-average probability ---
        if "aggregate" not in data:
            print(f"[ERROR] 'aggregate' key not found. Rerun GPU with updated n_sat.py."); return
        p_vars_mean = data["aggregate"]["p_vars"].numpy()[:num_vars_ksat]  # (V,)
        assign0 = (p_vars_mean >= 0.5).astype(int)
        conf0 = np.where(assign0 == 1, p_vars_mean, 1.0 - p_vars_mean)
        idx0 = np.argsort(-conf0)  # sorted by confidence descending
        vals0 = conf0[idx0]
        _write_rank_file(
            os.path.join(args.result_dir, "ranked_by_confidence_mean.txt"),
            idx0.tolist(), assign0[idx0].tolist(), vals0.tolist(), num_vars_ksat
        )
        ranked_file = os.path.join(args.result_dir, "ranked_by_confidence_mean.txt")
        init_cmd = f'python generate_phase_decision/generate_phase_decision.py -i "{ranked_file}" --phase_out "{args.result_dir}/{instance_name}_confidence_phase_mean.txt" --decision_out "{args.result_dir}/{instance_name}_confidence_decision_mean.txt"'
    else:
        # --- Single-batch mode: best / worst ---
        logits = data[args.mode]["vars"]                       # [V, 2]
        y_soft0 = torch.softmax(logits, dim=1)
        conf0, assign0 = torch.max(y_soft0, dim=1)
        conf0, assign0 = conf0[:num_vars_ksat], assign0[:num_vars_ksat]
        save_k = num_vars_ksat
        vals0, idx0 = torch.topk(conf0, k=save_k, largest=True, sorted=True)
        _write_rank_file(
            os.path.join(args.result_dir, "ranked_by_confidence_0.txt"),
            idx0.tolist(), assign0[idx0].tolist(), vals0.tolist(), save_k
        )
        ranked_file = os.path.join(args.result_dir, "ranked_by_confidence_0.txt")
        init_cmd = f'python generate_phase_decision/generate_phase_decision.py -i "{ranked_file}" --phase_out "{args.result_dir}/{instance_name}_phase_0.txt" --decision_out "{args.result_dir}/{instance_name}_decision_0.txt"'

    rc1, out1, err1 = run(init_cmd)
    if rc1 != 0:
        print(f"ERROR generate_phase rc={rc1}, stderr:\n{err1}", file=sys.stderr)

    print(f"Solution time: {time.time() - t0:.4f}s")

def run(cmd, cwd=None):
    p = subprocess.run(cmd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=cwd, text=True)
    return p.returncode, p.stdout, p.stderr

def _write_rank_file(path, idx_list, assign_list, conf_list, save_k):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    buf = io.StringIO()
    for i in range(save_k):
        buf.write(json.dumps({
            "confidence": float(conf_list[i]),
            "assignment": int(assign_list[i]),
            "index": int(idx_list[i])
        }) + "\n")
    with open(path, "w") as f:
        f.write(buf.getvalue())


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", "-m", choices=['best', 'worst', 'mean'], default='best')
    ap.add_argument("--result_dir", type=str, default="./3SAT")
    ap.add_argument("--instance_name", type=str, default="abc")
    args = ap.parse_args()
    main(args)