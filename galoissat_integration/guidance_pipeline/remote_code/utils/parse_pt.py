import argparse
from itertools import combinations
import json
import os
import time
# start_all = time.time()
import torch

def parse_cnf_to_clauses(cnf_string, n_SAT, num_vars_ori, num_clauses_ori, num_vars_converted, num_clauses_converted):
    vars_list = []
    neg_signs_list = []
    for line in cnf_string.strip().split('\n'):
        if line.startswith('c') or line.startswith('0') or line.startswith(' ') or line.startswith('p'):
            continue
        # elif line.startswith('p cnf'):
        #     _, _, num_vars, num_clauses = line.split()
        #     num_vars, num_clauses = int(num_vars), int(num_clauses)
        #     continue
        tokens = line.strip().split()
        if not tokens:
            continue
        literals = [int(x) for x in tokens[0:] if x != '0']
        if len(literals) != n_SAT:
            continue
        vars_list.append([abs(l) for l in literals])
        neg_signs_list.append([l < 0 for l in literals])
    vars_tensor = torch.tensor(vars_list, dtype=torch.long)         # shape: [num_clauses, n_SAT]
    neg_signs_tensor = torch.tensor(neg_signs_list, dtype=torch.bool)  # shape: [num_clauses, n_SAT]
    return {
        "vars": vars_tensor,
        "neg_signs": neg_signs_tensor,
        "num_vars_original": num_vars_ori,
        "num_vars_converted": num_vars_converted,
        "num_clauses_original": num_clauses_ori,
        "num_clauses_converted": num_clauses_converted,
    }

def load_cnf_from_file(file_path):
    with open(file_path, 'r') as file:
        return file.read()

def load_num_vars_from_cnf(file_path):
    with open(file_path, 'r') as file:
        for line in file:
            line = line.strip()
            if line.startswith('p cnf'):
                _, _, num_vars, num_clauses = line.split()
                return int(num_vars), int(num_clauses)
        raise ValueError("No 'p cnf' line found in CNF file.")

def main(args):
    # if args.cnf_file.endswith('.cnf'):
    #cnf_to_wcnf(args.cnf_file, "temp.wcnf", args.num_vars)
    #cnf_content = load_cnf_from_file("temp.wcnf")
    start= time.time()
    cnf_content = load_cnf_from_file(args.cnf_file)
    num_vars_ori, num_clauses_ori = load_num_vars_from_cnf(args.original_cnf_file)
    num_vars_converted, num_clauses_converted = load_num_vars_from_cnf(args.cnf_file)
    clause_tensors = parse_cnf_to_clauses(cnf_content, args.n_SAT, num_vars_ori, num_clauses_ori, num_vars_converted, num_clauses_converted)
    dirname = os.path.dirname(args.cnf_file)
    basename = os.path.basename(args.cnf_file).removesuffix(".cnf")
    clauses_file = os.path.join(dirname, f"{basename}.pt")
    torch.save(clause_tensors, clauses_file)
    parse_time = time.time() - start
    print(f"Preprocess time 2) .pt parsing time: {parse_time:.4f}")

    # csv_path = os.path.join(args.result_dir, "time_log.csv")
    # os.makedirs(args.result_dir, exist_ok=True)
    # print(f"Saved parsing time to {csv_path}\n")
    # with open(csv_path, 'a', newline='') as f:
    #     f.write(f"# parsing_time: {parse_time}\n")
    # print(time.time()-start_all)
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="Convert CNF to Python Boolean Expressions")
    parser.add_argument('--cnf_file', type=str, default="test.cnf", help="Path to the fixed size CNF file")
    parser.add_argument('--original_cnf_file', type=str, default="test.cnf", help="Path to the original CNF file")
    parser.add_argument('--n_SAT', type=int, default=3, help="The fixed number of literals in a clause.")
    # parser.add_argument('--result_dir', type=str, default="/results", help="Path to the CNF file")
    args_ = parser.parse_args()
    main(args_)
