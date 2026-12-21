# D-403 lab test: does a batched step carry the same update as a step one example at a time? leak.py showed no
# information crosses rows or reaches back from later positions (exactly 0), so the passes compute the same function
# and differ only in bf16 rounding, which this model amplifies (experts re-routed). What training uses is the step's
# mean gradient, so compare at that level, for steps of 8 as the trainer forms them:
#   A   one at a time (as phase 1 trained)
#   A2  one at a time, each padded by 32 (the same function, other rounding: how far 'equally right' runs fall apart)
#   B   batched as micro_batches() cuts the step (--batch-tokens 16384 --batch-max 16)
# right if cos(A, B) is no lower than cos(A, A2). Two steps: like lengths (sorted chunk, as trained) and mixed.
import statistics

srt = T.sort_chunks(rows, 64)
steps = {"like": srt[64:72], "mixed": [srt[i] for i in (0, 9, 18, 27, 36, 45, 54, 63)]}


def flat():
    g = torch.cat([p.grad.detach().float().flatten() for p in params])
    for p in params:
        p.grad = None
    W.CKPT.update(used=0)
    return g


def one_at_a_time(rs, pad=0):
    ls = []
    for r in rs:
        ids = r["ids"].long()
        if pad:
            ids = torch.cat([ids, torch.full((pad,), T.PAD_ID, dtype=torch.long)])
        x = ids.to(a.device).unsqueeze(0)
        p, m, n = r["n_prompt"], len(r["ids"]), len(ids)
        o = model(input_ids=x, logits_to_keep=n - (p - 1), use_cache=False)
        loss = F.cross_entropy(o.logits[0, 0:m - p].float(), x[0, p:m])
        (loss / len(rs)).backward()
        ls.append(float(loss))
    return ls, flat()


def batched(rs):
    ls = []
    for grp in T.micro_batches(rs, 16384, 16):
        losses = T.batch_reply_loss(model, grp, a.device)
        (losses.sum() / len(rs)).backward()
        ls += [float(v) for v in losses]
    return ls, flat()


def cos(u, v):
    return round(float(F.cosine_similarity(u, v, dim=0)), 4)


for name, rs in steps.items():
    t = time.time()
    la, A = one_at_a_time(rs)
    la2, A2 = one_at_a_time(rs, pad=32)
    lb, B = batched(rs)
    res = dict(lengths=[len(r["ids"]) for r in rs], passes=len(T.micro_batches(rs, 16384, 16)),
               cos_A_A2=cos(A, A2), cos_A_B=cos(A, B), cos_A2_B=cos(A2, B),
               norm=dict(A=round(float(A.norm()), 4), A2=round(float(A2.norm()), 4), B=round(float(B.norm()), 4)),
               mean_loss=dict(A=round(statistics.mean(la), 5), A2=round(statistics.mean(la2), 5),
                              B=round(statistics.mean(lb), 5)),
               seconds=round(time.time() - t, 1))
    out[name] = res
    print(name, res, flush=True)
