"""System 3: train small heads on the saved features and keep their validation scores.

    python ML/src/collision_train.py          # every model, seed and training size; resumable

A = GRU on the whole frame, B = GRU on whole frame + tiles, A1 / B1 = the same on one frame only.
Training uses the pilot clips; early stopping and every score use validation clips. Test is never read.
"""
import json
import time

import numpy as np
import pandas as pd
import torch
from torch import nn

from collision_data import CFG, WORK, balanced_pick
from collision_features import FEATURES, tile_boxes
from collision_metrics import IGNORE, INCIDENT, average_precision, label, windows

RUNS, SCORES = WORK / "runs", WORK / "scores"
MODELS = ("A", "B", "A1", "B1")
SIZES = (100, 200, CFG["pilot_clips"])
FRAMES = round(CFG["window_s"] * CFG["sample_fps"])
PENALTY = float(np.log(CFG["tile_pos_weight"]))  # undo the up-weighting of positive tiles when scoring


def clip_name(path):
    return path.split("/")[-1][:-4]


def motion_scores(motion):
    """Sudden motion change: frame difference divided by the median of the 2 s before it."""
    out = np.zeros(len(motion), np.float32)
    for k in range(5, len(motion)):
        out[k] = motion[k] / (np.median(motion[max(1, k - FRAMES):k]) + 1.0)
    return out


def load(device):
    """All features on the GPU plus one row per window."""
    meta = pd.read_csv(WORK / "splits.csv")
    meta = meta[meta.excluded.isna() & (meta.pilot | (meta.split == "val"))]
    clips = [(clip_name(r.path), "train" if r.pilot else "val", r) for r in meta.itertuples()]
    used = {name for name, _, _ in clips}
    clips += [(p.stem, "mine", None) for p in sorted(FEATURES.glob("*.npz"))
              if p.stem in ("13028616_1920_1080_30fps", "5009674-hd_1920_1080_25fps", "853908-hd_1920_1080_25fps")
              and p.stem not in used]
    store, rows, offset = [], [], 0
    boxes = tile_boxes(CFG["tiles"], CFG["tile_frac"])
    for name, split, row in clips:
        data = np.load(FEATURES / f"{name}.npz")
        features, sudden = data["features"], motion_scores(data["motion"])
        inside = [0] * len(boxes) if row is None else [
            int(x1 <= row.center_x <= x2 and y1 <= row.center_y <= y2) for x1, y1, x2, y2 in boxes]
        for first, start, end in windows(len(features), CFG["sample_fps"], CFG["window_s"], CFG["stride_s"]):
            lab = 0 if row is None else label(start, end, row.accident_time, CFG["normal_gap_s"], CFG["after_s"])
            rows.append({"clip": name, "split": split, "first": offset + first, "end": end, "label": lab,
                         "motion": float(sudden[first:first + FRAMES].max()),
                         "tiles": [i if lab == INCIDENT else 0 for i in inside]})
        store.append(torch.from_numpy(features))
        offset += len(features)
    info = {name: row for name, split, row in clips if row is not None}
    return torch.cat(store).to(device), pd.DataFrame(rows), info


class Head(nn.Module):
    def __init__(self, width, temporal):
        super().__init__()
        h = CFG["hidden"]
        self.inputs = nn.Sequential(nn.LayerNorm(width), nn.Linear(width, h))
        self.is_tile = nn.Embedding(2, h)
        self.act = nn.Sequential(nn.ReLU(), nn.Dropout(CFG["dropout"]))
        self.gru = nn.GRU(h, h, batch_first=True) if temporal else None
        self.frame = None if temporal else nn.Sequential(nn.Linear(h, h), nn.ReLU(), nn.Dropout(CFG["dropout"]))
        self.out = nn.Linear(h, 1)

    def forward(self, x):
        """x: (batch, crops, frames, width) -> (batch, crops) logits. Crop 0 is the whole frame."""
        b, c, t, w = x.shape
        flag = (torch.arange(c, device=x.device) > 0).long()
        x = self.act(self.inputs(x) + self.is_tile(flag)[None, :, None, :]).reshape(b * c, t, -1)
        x = self.gru(x)[0][:, -1] if self.gru is not None else self.frame(x[:, -1])
        return self.out(x).reshape(b, c)


def batch_of(store, firsts, kind):
    """(batch, crops, frames, width). One-frame models see the last frame of the window."""
    steps = torch.arange(FRAMES, device=store.device) if not kind.endswith("1") else \
        torch.tensor([FRAMES - 1], device=store.device)
    crops = 1 if kind.startswith("A") else store.shape[1]
    picked = store[firsts[:, None] + steps][:, :, :crops]  # (batch, frames, crops, width)
    return picked.permute(0, 2, 1, 3).float()


@torch.inference_mode()
def score(model, store, firsts, kind):
    model.eval()
    out = []
    for part in firsts.split(256):
        with torch.autocast("cuda", dtype=torch.float16):
            logits = model(batch_of(store, part, kind)).float()
        best = logits[:, 0] if logits.shape[1] == 1 else \
            torch.maximum(logits[:, 0], logits[:, 1:].max(1).values - PENALTY)
        out.append(torch.sigmoid(best).cpu())
    return torch.cat(out).numpy()


def sample(table, seed, epoch):
    """The same number of windows of each class from every clip, so long clips do not dominate."""
    rng = np.random.default_rng([seed, epoch])
    picked = []
    for _, group in table.groupby(["clip", "label"], sort=True):
        picked += list(rng.choice(group.index, CFG["windows_per_class"], replace=len(group) < CFG["windows_per_class"]))
    return rng.permutation(picked)


def train(store, table, clips, kind, seed, size):
    """Returns scores for every window from the best epoch (by validation PR-AUC)."""
    device = store.device
    tag = f"{kind}_seed{seed}_n{size}"
    checkpoint = RUNS / f"{tag}.pt"
    torch.manual_seed(seed)
    model = Head(store.shape[2], temporal=not kind.endswith("1")).to(device)
    optimiser = torch.optim.AdamW(model.parameters(), lr=CFG["lr"], weight_decay=CFG["weight_decay"])
    scaler = torch.amp.GradScaler("cuda")
    state = {"epoch": 0, "best": -1.0, "best_epoch": 0, "best_model": None, "stale": 0, "seconds": 0.0}
    if checkpoint.exists():
        saved = torch.load(checkpoint, weights_only=False)
        model.load_state_dict(saved["model"])
        optimiser.load_state_dict(saved["optimiser"])
        scaler.load_state_dict(saved["scaler"])
        state = saved["state"]

    training = table[(table.split == "train") & table["clip"].isin(clips) & (table.label != IGNORE)]
    validation = table[(table.split == "val") & (table.label != IGNORE)]
    val_firsts = torch.tensor(validation["first"].to_numpy(), device=device)
    firsts = torch.tensor(table["first"].to_numpy(), device=device)
    labels = torch.tensor(table.label.to_numpy(), device=device).float()
    tiles = torch.tensor(np.stack(table.tiles.to_numpy()), device=device).float()

    while state["epoch"] < CFG["epochs"] and state["stale"] < CFG["patience"]:
        began = time.time()
        torch.manual_seed(seed * 1000 + state["epoch"])
        order = torch.tensor(sample(training, seed, state["epoch"]), device=device)
        positive = labels[order].sum()
        weight = (len(order) - positive) / positive
        model.train()
        for part in order.split(CFG["batch"]):
            with torch.autocast("cuda", dtype=torch.float16):
                logits = model(batch_of(store, firsts[part], kind))
                loss = nn.functional.binary_cross_entropy_with_logits(logits[:, 0], labels[part], pos_weight=weight)
                if logits.shape[1] > 1:
                    loss = loss + nn.functional.binary_cross_entropy_with_logits(
                        logits[:, 1:], tiles[part], pos_weight=torch.tensor(CFG["tile_pos_weight"], device=device))
            optimiser.zero_grad()
            scaler.scale(loss).backward()
            scaler.step(optimiser)
            scaler.update()
        ap = average_precision(validation.label, score(model, store, val_firsts, kind))
        state["epoch"] += 1
        state["stale"] += 1
        if ap > state["best"]:
            state.update(best=ap, best_epoch=state["epoch"], stale=0,
                         best_model={k: v.cpu().clone() for k, v in model.state_dict().items()})
        state["seconds"] += time.time() - began
        temporary = checkpoint.with_suffix(".tmp")
        torch.save({"model": model.state_dict(), "optimiser": optimiser.state_dict(),
                    "scaler": scaler.state_dict(), "state": state}, temporary)
        temporary.replace(checkpoint)

    model.load_state_dict(state["best_model"])
    np.save(SCORES / f"{tag}.npy", score(model, store, firsts, kind))
    return state


def main():
    RUNS.mkdir(parents=True, exist_ok=True)
    SCORES.mkdir(parents=True, exist_ok=True)
    torch.backends.cudnn.deterministic = True
    device = "cuda"
    torch.cuda.reset_peak_memory_stats()
    store, table, info = load(device)
    table.drop(columns="tiles").to_csv(SCORES / "windows.csv", index=False)

    meta = pd.read_csv(WORK / "splits.csv")
    pilot = meta[meta.pilot]
    subsets = {n: {clip_name(p) for p in pilot.loc[balanced_pick(pilot, n, CFG["seed"])].path} for n in SIZES}

    log = {}
    for size in SIZES:
        for kind in MODELS:
            if size != CFG["pilot_clips"] and kind.endswith("1"):
                continue  # the smaller sizes are only for the learning curve of A and B
            for seed in CFG["model_seeds"]:
                state = train(store, table, subsets[size], kind, seed, size)
                log[f"{kind}_seed{seed}_n{size}"] = {k: state[k] for k in ("best", "best_epoch", "epoch", "seconds")}
                print(f"{kind} seed {seed} n {size}: val PR-AUC {state['best']:.3f} "
                      f"(epoch {state['best_epoch']} of {state['epoch']}, {state['seconds']:.0f} s)", flush=True)
    peak = torch.cuda.max_memory_reserved() / 2**20
    (WORK / "train_log.json").write_text(json.dumps({"runs": log, "peak_vram_mib": peak}, indent=1))
    print(f"peak GPU memory reserved {peak:.0f} MiB")


if __name__ == "__main__":
    main()
