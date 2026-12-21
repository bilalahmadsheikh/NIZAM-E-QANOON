# D-403 lab test: exact leak checks (no rounding can make these nonzero). Loss on r1 only, in a pass [r1 padded, r2]:
#   row  = largest gradient reaching r2's input embeddings      (must be exactly 0: rows must not mix)
#   ahead = largest gradient reaching r1's padding positions    (must be exactly 0: nothing reads later positions)
#   own  = largest gradient on r1's own positions (scale)
# under each configuration, switched cumulatively: as trained; eager; torch DeltaNet; torch checkpoint; dense QSA.
import functools

import transformers.integrations.hub_kernels as hk
from transformers.modeling_layers import GradientCheckpointingLayer

r1 = min(rows, key=lambda r: abs(len(r["ids"]) - 900))
r2 = min(rows, key=lambda r: abs(len(r["ids"]) - 1100))
p1, m1 = r1["n_prompt"], len(r1["ids"])
grab = {}


def hook(mod, inp, o):
    o.retain_grad()
    grab["emb"] = o


h = model.get_input_embeddings().register_forward_hook(hook)


def check(name):
    t = time.time()
    n = max(m1, len(r2["ids"]))
    xs = [torch.cat([r["ids"].long(), torch.full((n - len(r["ids"]),), T.PAD_ID, dtype=torch.long)]) for r in (r1, r2)]
    x = torch.stack(xs).to(a.device)
    o = model(input_ids=x, logits_to_keep=n - (p1 - 1), use_cache=False)
    loss = F.cross_entropy(o.logits[0, 0:m1 - p1].float(), x[0, p1:m1])
    loss.backward()
    g = grab["emb"].grad.float()
    res = dict(row=float(g[1].abs().max()), ahead=float(g[0, m1:].abs().max()), own=float(g[0, :m1].abs().max()),
               loss=float(loss), seconds=round(time.time() - t, 1))
    for p in params:
        p.grad = None
    W.CKPT.update(used=0)
    out[name] = res
    print(name, res, flush=True)


try:
    W.apply_compile("residual")
    check("0_as_trained")
    W.apply_compile("none")
    check("1_eager")
    keep.setdefault("exporting", hk.is_torchdynamo_exporting)
    hk.is_torchdynamo_exporting = lambda: True
    check("2_eager_torchdelta")
    for m in model.modules():
        if isinstance(m, GradientCheckpointingLayer) and getattr(m, "gradient_checkpointing", False):
            m._gradient_checkpointing_func = functools.partial(torch.utils.checkpoint.checkpoint, use_reentrant=False)
    check("3_plus_torch_checkpoint")
    W.qsa_blocks(False)
    W.set_attn(model, "sdpa")
    check("4_plus_dense_qsa")
finally:
    h.remove()
    # back to the training setup for the next test
    hk.is_torchdynamo_exporting = keep["exporting"]
    W.qsa_blocks(True)
    W.set_attn(model, "qsa_blocks")
    W.use_host_checkpoint(model)
    W.apply_compile("residual")
