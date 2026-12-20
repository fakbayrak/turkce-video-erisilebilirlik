"""TURNA LoRA ince ayar betiği (#39b)."""
from __future__ import annotations

import argparse
import gc
import json
import math
import random
import time
from pathlib import Path

import torch
from peft import LoraConfig, TaskType, get_peft_model
from torch.utils.data import DataLoader, Dataset
from transformers import AutoModelForSeq2SeqLM, AutoTokenizer, get_cosine_schedule_with_warmup

from tvacc.compress_data import format_turna_input, load_allowed_clips
from tvacc.turna_compress import DEFAULT_ADAPTER_DIR, MODEL_ID, _patch_hf, ensure_eos


def _set_seed(seed: int) -> None:
    random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def _read_jsonl(path: Path) -> list[dict]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


class CompressDataset(Dataset):
    def __init__(self, rows: list[dict], tokenizer, max_src_len: int, max_tgt_len: int) -> None:
        self.items: list[tuple[list[int], list[int], list[int]]] = []
        eos_id = tokenizer.eos_token_id
        if eos_id is None:
            raise ValueError("tokenizer.eos_token_id tanımlı değil.")
        src_trunc = 0
        tgt_trunc = 0
        for row in rows:
            src_text = format_turna_input(row["kaynak"], row["etiket_hece"])
            tgt_text = row["cikti"].strip()
            src_raw = tokenizer(src_text, truncation=False, add_special_tokens=True)["input_ids"]
            tgt_raw = tokenizer(text_target=tgt_text, truncation=False, add_special_tokens=True)["input_ids"]
            src_need = len(src_raw) + (0 if src_raw and src_raw[-1] == eos_id else 1)
            tgt_need = len(tgt_raw) + (0 if tgt_raw and tgt_raw[-1] == eos_id else 1)
            if src_need > max_src_len:
                src_trunc += 1
            if tgt_need > max_tgt_len:
                tgt_trunc += 1
            src_ids = ensure_eos(src_raw, eos_id, max_length=max_src_len)
            tgt_ids = ensure_eos(tgt_raw, eos_id, max_length=max_tgt_len)
            src_mask = [1] * len(src_ids)
            assert src_ids[-1] == eos_id and tgt_ids[-1] == eos_id
            self.items.append((src_ids, src_mask, tgt_ids))
        self.src_trunc = src_trunc
        self.tgt_trunc = tgt_trunc

    def __len__(self) -> int:
        return len(self.items)

    def __getitem__(self, idx: int) -> tuple[list[int], list[int], list[int]]:
        return self.items[idx]


def _make_collate_fn(pad_id: int):
    def collate(batch: list[tuple[list[int], list[int], list[int]]]) -> dict[str, torch.Tensor]:
        max_src = max(len(x[0]) for x in batch)
        max_tgt = max(len(x[2]) for x in batch)
        input_ids, attention_mask, labels = [], [], []
        for s_ids, s_mask, t_ids in batch:
            sp = max_src - len(s_ids)
            tp = max_tgt - len(t_ids)
            input_ids.append(s_ids + [pad_id] * sp)
            attention_mask.append(s_mask + [0] * sp)
            labels.append(t_ids + [-100] * tp)
        return {
            "input_ids": torch.tensor(input_ids, dtype=torch.long),
            "attention_mask": torch.tensor(attention_mask, dtype=torch.long),
            "labels": torch.tensor(labels, dtype=torch.long),
        }

    return collate


def _evaluate(model, loader: DataLoader, device: str) -> float:
    model.eval()
    total_loss = 0.0
    total_items = 0
    with torch.no_grad():
        for batch in loader:
            bs = batch["input_ids"].size(0)
            batch = {k: v.to(device) for k, v in batch.items()}
            with torch.amp.autocast("cuda", dtype=torch.bfloat16, enabled=device.startswith("cuda")):
                loss = model(**batch).loss
            total_loss += float(loss.item()) * bs
            total_items += bs
    return total_loss / max(total_items, 1)


def _train_once(
    args,
    train_rows: list[dict],
    val_rows: list[dict],
    tokenizer,
    batch_size: int,
    grad_accum: int,
    use_grad_ckpt: bool,
) -> dict:
    device = "cuda" if torch.cuda.is_available() else "cpu"
    _set_seed(args.seed)
    if device.startswith("cuda"):
        torch.cuda.empty_cache()
        torch.cuda.reset_peak_memory_stats()

    train_ds = CompressDataset(train_rows, tokenizer, args.max_source_length, args.max_target_length)
    val_ds = CompressDataset(val_rows, tokenizer, args.max_source_length, args.max_target_length)
    eos_id = tokenizer.eos_token_id
    assert train_ds[0][0][-1] == eos_id and train_ds[0][2][-1] == eos_id, "EOS token eksik!"
    assert val_ds[0][0][-1] == eos_id and val_ds[0][2][-1] == eos_id, "Val EOS token eksik!"
    print(
        f"Veri: train={len(train_ds)} (trunc src={train_ds.src_trunc}, tgt={train_ds.tgt_trunc}), "
        f"val={len(val_ds)} (trunc src={val_ds.src_trunc}, tgt={val_ds.tgt_trunc}) | "
        f"bs={batch_size}, grad_accum={grad_accum}, grad_ckpt={use_grad_ckpt} | "
        f"EOS doğrulandı (src_tail={train_ds[0][0][-3:]}, tgt_tail={train_ds[0][2][-3:]})"
    )

    collate_fn = _make_collate_fn(tokenizer.pad_token_id)
    gen = torch.Generator().manual_seed(args.seed)
    train_loader = DataLoader(train_ds, batch_size=batch_size, shuffle=True, collate_fn=collate_fn, generator=gen)
    val_loader = DataLoader(val_ds, batch_size=batch_size, shuffle=False, collate_fn=collate_fn)

    base = AutoModelForSeq2SeqLM.from_pretrained(MODEL_ID, dtype=torch.bfloat16)
    base.config.use_cache = False
    if use_grad_ckpt:
        base.gradient_checkpointing_enable()
        base.enable_input_require_grads()

    lora_cfg = LoraConfig(
        task_type=TaskType.SEQ_2_SEQ_LM,
        r=args.lora_r,
        lora_alpha=args.lora_alpha,
        lora_dropout=args.lora_dropout,
        target_modules=["q", "k", "v", "o"],
    )
    model = get_peft_model(base, lora_cfg).to(device)
    model.print_trainable_parameters()
    trainable_params = [p for p in model.parameters() if p.requires_grad]
    n_trainable = sum(p.numel() for p in trainable_params)

    steps_per_epoch = math.ceil(len(train_loader) / grad_accum)
    total_steps = steps_per_epoch * args.epochs
    warmup_steps = max(1, int(round(total_steps * args.warmup_ratio)))

    optimizer = torch.optim.AdamW(trainable_params, lr=args.lr, weight_decay=0.01)
    scheduler = get_cosine_schedule_with_warmup(optimizer, warmup_steps, total_steps)

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    best_val_loss = float("inf")
    best_epoch = 0
    history: list[dict] = []
    t0 = time.perf_counter()

    try:
        for epoch in range(1, args.epochs + 1):
            ep_t0 = time.perf_counter()
            model.train()
            optimizer.zero_grad(set_to_none=True)
            total_train_loss = 0.0
            total_items = 0
            n_batches = len(train_loader)

            for step, batch in enumerate(train_loader, start=1):
                bs = batch["input_ids"].size(0)
                batch = {k: v.to(device) for k, v in batch.items()}
                # Son kısmi birikim grubunun böleni gerçek adım sayısına göre hesaplanır.
                rem_start = ((step - 1) // grad_accum) * grad_accum
                window = min(grad_accum, n_batches - rem_start)
                with torch.amp.autocast("cuda", dtype=torch.bfloat16, enabled=device.startswith("cuda")):
                    loss = model(**batch).loss
                total_train_loss += float(loss.item()) * bs
                total_items += bs
                (loss / window).backward()

                if step % grad_accum == 0 or step == n_batches:
                    torch.nn.utils.clip_grad_norm_(trainable_params, args.grad_clip)
                    optimizer.step()
                    scheduler.step()
                    optimizer.zero_grad(set_to_none=True)

            train_loss = total_train_loss / max(total_items, 1)
            val_loss = _evaluate(model, val_loader, device)
            ep_sec = time.perf_counter() - ep_t0
            lr_now = scheduler.get_last_lr()[0]
            saved = val_loss < best_val_loss
            if saved:
                best_val_loss = val_loss
                best_epoch = epoch
                model.save_pretrained(out_dir)
                tokenizer.save_pretrained(out_dir)

            row = {
                "epoch": epoch,
                "train_loss": round(train_loss, 5),
                "val_loss": round(val_loss, 5),
                "lr": round(lr_now, 8),
                "epoch_sec": round(ep_sec, 2),
                "saved_best": saved,
            }
            history.append(row)
            print(
                f"Epoch {epoch}/{args.epochs} | train_loss={train_loss:.4f} | val_loss={val_loss:.4f} "
                f"| lr={lr_now:.2e} | {ep_sec:.1f}s {'[BEST]' if saved else ''}"
            )
    except torch.cuda.OutOfMemoryError:
        del model, base, optimizer, scheduler
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        raise

    total_sec = time.perf_counter() - t0
    peak_alloc = torch.cuda.max_memory_allocated() / 1e9 if device.startswith("cuda") else 0.0
    peak_res = torch.cuda.max_memory_reserved() / 1e9 if device.startswith("cuda") else 0.0

    metrics = {
        "model_id": MODEL_ID,
        "out_dir": str(out_dir),
        "train_file": args.train,
        "val_file": args.val,
        "train_size": len(train_ds),
        "val_size": len(val_ds),
        "src_truncated": {"train": train_ds.src_trunc, "val": val_ds.src_trunc},
        "tgt_truncated": {"train": train_ds.tgt_trunc, "val": val_ds.tgt_trunc},
        "hyperparams": {
            "epochs": args.epochs,
            "batch_size": batch_size,
            "grad_accum": grad_accum,
            "grad_ckpt": use_grad_ckpt,
            "effective_batch_size": batch_size * grad_accum,
            "lr": args.lr,
            "warmup_ratio": args.warmup_ratio,
            "grad_clip": args.grad_clip,
            "max_source_length": args.max_source_length,
            "max_target_length": args.max_target_length,
            "lora_r": args.lora_r,
            "lora_alpha": args.lora_alpha,
            "lora_dropout": args.lora_dropout,
            "target_modules": ["q", "k", "v", "o"],
            "seed": args.seed,
        },
        "trainable_params": n_trainable,
        "best_epoch": best_epoch,
        "best_val_loss": round(best_val_loss, 5),
        "peak_vram_gb": round(peak_alloc, 3),
        "peak_vram_reserved_gb": round(peak_res, 3),
        "total_time_sec": round(total_sec, 2),
        "history": history,
    }
    (out_dir / "training_metrics.json").write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(
        f"TAMAMLANDI | best_epoch={best_epoch} best_val_loss={best_val_loss:.4f} "
        f"| peak_vram={peak_alloc:.2f}GB (res {peak_res:.2f}GB) | süre={total_sec:.1f}s"
    )
    return metrics


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", default="data/processed/compress_train.jsonl")
    ap.add_argument("--val", default="data/processed/compress_val.jsonl")
    ap.add_argument("--splits", default="data/annotations/splits.json")
    ap.add_argument("--out-dir", default=str(DEFAULT_ADAPTER_DIR))
    ap.add_argument("--epochs", type=int, default=8)
    ap.add_argument("--batch-size", type=int, default=4)
    ap.add_argument("--grad-accum", type=int, default=4)
    ap.add_argument(
        "--grad-ckpt",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Bellek tasarrufu için gradient checkpointing (varsayılan açık; --no-grad-ckpt ile kapatılır)",
    )
    ap.add_argument("--lr", type=float, default=3e-4)
    ap.add_argument("--warmup-ratio", type=float, default=0.1)
    ap.add_argument("--grad-clip", type=float, default=1.0)
    ap.add_argument("--max-source-length", type=int, default=160)
    ap.add_argument("--max-target-length", type=int, default=96)
    ap.add_argument("--lora-r", type=int, default=16)
    ap.add_argument("--lora-alpha", type=int, default=32)
    ap.add_argument("--lora-dropout", type=float, default=0.05)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    allowed, test_clips = load_allowed_clips(Path(args.splits))
    train_rows = _read_jsonl(Path(args.train))
    val_rows = _read_jsonl(Path(args.val))
    for name, rows in (("train", train_rows), ("val", val_rows)):
        for r in rows:
            clip = r.get("klip")
            if clip in test_clips or clip not in allowed:
                raise ValueError(f"{name} içinde izin verilmeyen/test klibi: {clip}")
    assert {r["kaynak"] for r in train_rows}.isdisjoint({r["kaynak"] for r in val_rows})

    _patch_hf()
    tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)

    eff = args.batch_size * args.grad_accum
    attempts: list[tuple[int, int, bool]] = [(args.batch_size, args.grad_accum, args.grad_ckpt)]
    for fb_bs, fb_gc in ((8, False), (4, True), (2, True)):
        if fb_bs < args.batch_size or (fb_bs == args.batch_size and fb_gc and not args.grad_ckpt):
            fb_ga = max(1, math.ceil(eff / fb_bs))
            cand = (fb_bs, fb_ga, fb_gc)
            if cand not in attempts:
                attempts.append(cand)

    for idx, (bs, ga, gc_flag) in enumerate(attempts):
        try:
            _train_once(args, train_rows, val_rows, tokenizer, bs, ga, gc_flag)
            return
        except torch.cuda.OutOfMemoryError:
            if idx == len(attempts) - 1:
                raise
            nxt = attempts[idx + 1]
            print(f"OOM algılandı; bs={nxt[0]}, grad_accum={nxt[1]}, grad_ckpt={nxt[2]} ile yeniden deneniyor.")


if __name__ == "__main__":
    main()
