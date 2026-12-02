import argparse, time, os

def read_cnf_file(filepath):
    clauses = []
    max_var = 0
    with open(filepath, 'r') as f:
        for line in f:
            line = line.strip()
            if line == '' or line.startswith('c') or line.startswith('p'):
                continue  # Skip comments
            else:
                literals = list(map(int, line.split()))
                if literals[-1] == 0:
                    literals = literals[:-1]
                max_var = max(max_var, max(map(abs, literals)))
                clauses.append(literals)
    return clauses, max_var

def to_3sat(clauses, start_aux_var):
    new_clauses = []
    aux_var = start_aux_var + 1

    for clause in clauses:
        if len(clause) == 3:
            new_clauses.append(clause)
        elif len(clause) == 1:
            a = clause[0]
            new_clauses.append([a, a, a])
        elif len(clause) == 2:
            a, b = clause
            new_clauses.append([a, b, b])  # make it 3-literal
        elif len(clause) > 3:
            a, b = clause[0], clause[1]
            z = aux_var
            aux_var += 1
            new_clauses.append([a, b, z])
            for i in range(2, len(clause) - 1):
                a = -z
                b = clause[i]
                z = aux_var
                aux_var += 1
                new_clauses.append([a, b, z])
            final_lit1 = -z
            final_lit2 = clause[-1]
            new_clauses.append([final_lit1, final_lit2, final_lit2])
        else:
            raise ValueError(f"Invalid clause length: {clause}")
    return new_clauses, aux_var - 1

def write_cnf_file(filepath, clauses, num_vars):
    with open(filepath, 'w') as f:
        f.write(f"p cnf {num_vars} {len(clauses)}\n")
        for clause in clauses:
            f.write(" ".join(map(str, clause)) + " 0\n")
             
def main(args):
    start = time.time()
    clauses, max_var = read_cnf_file(args.input_cnf)
    converted_clauses, new_max_var = to_3sat(clauses, max_var)
    write_cnf_file(args.output_cnf, converted_clauses, new_max_var)
    elapsed = time.time() - start
    print(f"Preprocess time 1) to_3SAT conversion time: {elapsed:.4f}")
    # print(f"Saved converted cnf to {args.output_cnf}")
    # csv_path = os.path.join(args.result_dir, "time_log.csv")
    # os.makedirs(args.result_dir, exist_ok=True)
    # with open(csv_path, 'w', newline='') as f:
    #     f.write(f"# Fixed k-SAT conversion time: {elapsed}\n")

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="Run the model.")
    parser.add_argument('--input_cnf', type=str, default='./sgen_kSAT/41f4cb4992a481c9d43e2e1a4e2349ac-sgen1-sat-180-100.cnf', help="The cnf file.")
    parser.add_argument('--output_cnf', type=str, default='./sgen_3SAT/sgen1-sat-180-100_3SAT.cnf', help="The output cnf file")

    args_ = parser.parse_args()
    main(args_)