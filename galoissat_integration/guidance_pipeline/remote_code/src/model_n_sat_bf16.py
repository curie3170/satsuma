import torch
import torch.nn.functional as F
import torch.nn as nn

def gumbel_softmax(logits, tau=1, hard=False, eps=1e-10, dim=-1):
    # type: (Tensor, float, bool, float, int) -> Tensor
    def _gen_gumbels():
        gumbels = -torch.empty_like(logits).exponential_().log()
        if torch.isnan(gumbels).sum() or torch.isinf(gumbels).sum():
            # to avoid zero in exp output
            gumbels = _gen_gumbels()
        return gumbels

    gumbels = _gen_gumbels()  # ~Gumbel(0,1)
    gumbels = (logits + gumbels) / tau  # ~Gumbel(logits,tau)
    y_soft = gumbels.softmax(dim)

    if hard:
        # Straight through.
        index = y_soft.max(dim, keepdim=True)[1]
        y_hard = torch.zeros_like(logits).scatter_(dim, index, 1.0)
        ret = y_hard - y_soft.detach() + y_soft
    else:
        # Reparametrization trick.
        ret = y_soft
    return ret, y_soft

def _compute_clause_value_tensor_kSAT(var_tensor, clause_vars, clause_signs):
    """
    var_tensor: (num_vars, 2, batch), float dtype, requires_grad
    clause_vars: (num_clauses, k), Long
    clause_signs: (num_clauses, k), Bool  (True means negative)
    Return: (num_clauses, batch)
    """
    device = var_tensor.device
    dtype  = var_tensor.dtype
    C, k = clause_vars.shape
    B = var_tensor.size(2)

    vt = var_tensor[:, 1, :]  # (num_vars, batch)

    # prod = ∏_{lit} (1 - term_lit)
    prod = torch.ones(C, B, dtype=dtype, device=device)

    for lit in range(k):
        # values_lit: (C, B)
        idx = clause_vars[:, lit]  # (C,)
        values_lit = vt.index_select(0, idx)
        s = clause_signs[:, lit].view(C, 1).to(dtype)
        # comp = (1 - term) in boolean computation form
        comp = (1 - s) + (2 * s - 1) * values_lit 
        prod.mul_(comp)
        del values_lit, comp

    clause_value = 1 - prod  # (C, B)
    return clause_value

class MaxSATNet(nn.Module):
    def __init__(self, num_vars, batch, clauses, device):
        super(MaxSATNet, self).__init__()
        self.vars = nn.Parameter(torch.rand(num_vars, 2, batch, device=device, dtype=torch.bfloat16))
        # self.n_SAT = n_SAT

        # Prepare tensors for fast access
        self.register_buffer("clause_vars", clauses["vars"] - 1)
        self.register_buffer("clause_signs", clauses["neg_signs"])

    def forward(self, temperature=1.0):
        var_values = F.gumbel_softmax(self.vars, tau=temperature, hard=True, dim=1)
        #var_values = F.softmax(self.vars, dim=1)
        # Compute positive clause values
        r_values =  _compute_clause_value_tensor_kSAT(var_values, self.clause_vars, self.clause_signs)
        output = r_values.sum(dim=0)
        # var_values_hard = F.one_hot(var_values.argmax(dim=1), num_classes=2).float().permute(0,2,1)
        # print(compute_clause_value_tensor_3SAT(var_values_hard, self.clause_vars, self.clause_signs, index=1).sum(dim=0).max().item())    
        return output 