import os
import math, json
import argparse

def clean_cnf_file(infile, out_dir):
    file_name = os.path.basename(infile)
    outfile = os.path.join(out_dir, file_name)
    with open(infile, 'r') as f:
        lines = f.readlines()
    while lines and lines[-1].strip() in ['%', '0', '']:
        lines.pop()
    with open(outfile, 'w') as f:
        f.writelines(lines)
    print(f"[INFO] Clean CNF saved at {outfile}")
    return 

def filter_topk_list(topk_list, num_vars):
    seen = set()
    result = []
    for topk in topk_list:
        val = math.ceil(num_vars * topk)
        if val not in seen:
            seen.add(val)
            result.append(topk)
    return result

def main(args):
    # 1. abc.cnf (cleaned file)
    os.makedirs(args.out_dir, exist_ok=True)
    clean_cnf_file(args.cnf_file, args.out_dir)
    
    # 2. Save abc_2SAT_sol_0_top_0.05.cnf
    dir_name = os.path.dirname(args.cnf_file)
    base_name = os.path.basename(args.cnf_file)
    file_name = os.path.splitext(base_name)[0]
    nSAT_list = [args.n_SAT] # [3] #[2, 3, 4, 5]
    try:
        with open(args.cnf_file, 'r') as f:
            lines = f.readlines()
        for i, line in enumerate(lines):
            if line.startswith('p cnf'):
                header_index = i
                num_vars = int(line.split()[2])
                num_clauses = int(line.split()[3])
                break
    except FileNotFoundError:
        return
    topk_list = [0.0005] #[0.05, 0.02, 0.01, 0.005, 0.001, 0.0005, 0.0001]
    filtered_topk = filter_topk_list(topk_list, num_vars)
    for nSAT in nSAT_list:
        for idx in range(args.num_samples):
            ranked_file = os.path.join(os.path.join(dir_name, f'results_{nSAT}SAT'), f'ranked_by_confidence_{idx}.txt')
            for topk in filtered_topk:
                new_unit_clauses = []
                output_file_name = f"{file_name}_{nSAT}SAT_sol_{idx}_topk_{topk}.cnf"
                output_cnf_path = os.path.join(args.out_dir, output_file_name)
                try:
                    with open(ranked_file, 'r') as f:
                        for i, line in enumerate(f):
                            if i >= topk:
                                break
                            item = json.loads(line)
                            var_id = item["index"] + 1
                            lit = var_id if item["assignment"] == 1 else -var_id
                            new_unit_clauses.append(f"{lit} 0\n")
                except FileNotFoundError:
                    return
                updated_clause_count = num_clauses + len(new_unit_clauses)
                local_lines = list(lines)
                local_lines[0] = f"p cnf {num_vars} {updated_clause_count}\n"
                with open(output_cnf_path, 'w') as f:
                    f.writelines(local_lines)
                    if lines and  lines[-1].endswith('\n'):
                        f.writelines(new_unit_clauses)
                    else:
                        f.write('\n')
                        f.writelines(new_unit_clauses)
            

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="Run the model.")
    parser.add_argument('--cnf_file', type=str, default='./dataset/sgen/sgen.cnf', help="The cnf file whose directory has all ranked_by_confidence results.")
    parser.add_argument('--num_samples', type=int, default=100, help="The number of generated solutions")
    parser.add_argument('--n_SAT', type=int, default=3, help="The number of generated solutions")
    parser.add_argument('--out_dir', type=str, default='./3SAT', help="The directory for saving results.")
    args_ = parser.parse_args()
    main(args_)