"""QLoRA fine-tuning trainer for M10t (Qwen2.5-1.5B-Instruct) with Before/After metrics.

Features built for reliability and viva clarity:
1. Logs pre-training Baseline validation loss BEFORE optimizer step 1 (Before vs After curve).
2. Computes loss ONLY on assistant JSON tokens (system/user tokens masked to -100).
3. Evaluates val_loss + token accuracy after every epoch with Cosine LR + Early Stopping.
4. Supports both Colab/Kaggle T4 (--profile t4) and local 4 GB GPU (--profile laptop-4gb).

Usage:
    python -m jobs.finetune.02_train_qlora --profile t4 --epochs 6
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from backend.shared.config import PROJECT_ROOT, load_yaml_file

FINETUNE_DIR = PROJECT_ROOT / "jobs" / "finetune"
DEFAULT_CONFIG = FINETUNE_DIR / "config.yaml"
DEFAULT_OUTPUT = FINETUNE_DIR / "artifacts"


def format_chatml_prompt_and_target(
    messages: list[dict[str, str]],
) -> tuple[str, str]:
    """Render standard Qwen2.5 ChatML prompt (system + user) and assistant JSON completion."""
    sys_msg = messages[0]["content"]
    usr_msg = messages[1]["content"]
    ast_msg = messages[2]["content"]
    prompt = (
        f"<|im_start|>system\n{sys_msg}<|im_end|>\n"
        f"<|im_start|>user\n{usr_msg}<|im_end|>\n"
        "<|im_start|>assistant\n"
    )
    completion = f"{ast_msg}<|im_end|>\n"
    return prompt, completion


def tokenize_and_mask_example(
    tokenizer: Any,
    messages: list[dict[str, str]],
    max_seq_length: int,
) -> dict[str, list[int]]:
    """Tokenize ChatML example and mask non-assistant tokens with label=-100."""
    prompt_txt, completion_txt = format_chatml_prompt_and_target(messages)
    prompt_ids: list[int] = tokenizer(
        prompt_txt,
        add_special_tokens=False,
    )["input_ids"]
    comp_ids: list[int] = tokenizer(
        completion_txt,
        add_special_tokens=False,
    )["input_ids"]

    # Preserve full assistant completion even if prompt is slightly near budget
    max_prompt_len = max(64, max_seq_length - len(comp_ids))
    if len(prompt_ids) > max_prompt_len:
        prompt_ids = prompt_ids[:max_prompt_len]

    input_ids = (prompt_ids + comp_ids)[:max_seq_length]
    labels = ([-100] * len(prompt_ids) + comp_ids)[:max_seq_length]
    attention_mask = [1] * len(input_ids)
    return {
        "input_ids": input_ids,
        "attention_mask": attention_mask,
        "labels": labels,
    }


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]


@dataclass
class ChatMLPaddingCollator:
    """Pad variable-length sequences cleanly, masking padding positions with -100."""

    pad_token_id: int

    def __call__(self, features: list[dict[str, list[int]]]) -> dict[str, Any]:
        import torch

        max_len = max(len(f["input_ids"]) for f in features)
        batch_ids: list[list[int]] = []
        batch_mask: list[list[int]] = []
        batch_labels: list[list[int]] = []
        for f in features:
            pad_len = max_len - len(f["input_ids"])
            batch_ids.append(f["input_ids"] + [self.pad_token_id] * pad_len)
            batch_mask.append(f["attention_mask"] + [0] * pad_len)
            batch_labels.append(f["labels"] + [-100] * pad_len)

        return {
            "input_ids": torch.tensor(batch_ids, dtype=torch.long),
            "attention_mask": torch.tensor(batch_mask, dtype=torch.long),
            "labels": torch.tensor(batch_labels, dtype=torch.long),
        }


def _preprocess_logits_for_metrics(logits: Any, _labels: Any) -> Any:
    """Reduce memory during eval by keeping token argmax instead of 151k vocab logits."""
    if isinstance(logits, tuple):
        logits = logits[0]
    return logits.argmax(dim=-1)


def _compute_token_accuracy(eval_pred: Any) -> dict[str, float]:
    """Compute exact next-token accuracy exclusively over unmasked assistant JSON tokens."""
    import numpy as np

    preds, labels = eval_pred
    if getattr(preds, "ndim", 2) == 3:
        preds = np.argmax(preds, axis=-1)
    shift_preds = preds[:, :-1]
    shift_labels = labels[:, 1:]
    mask = shift_labels != -100
    total = int(mask.sum())
    if total == 0:
        return {"token_accuracy": 0.0}
    correct = int((shift_preds[mask] == shift_labels[mask]).sum())
    return {"token_accuracy": round(correct / total, 4)}


def _save_training_plots(history_rows: list[dict[str, Any]], out_dir: Path) -> None:
    """Save loss & accuracy PNG curves plus CSV for report and viva inspection."""
    csv_path = out_dir / "training_history.csv"
    fieldnames = [
        "epoch",
        "step",
        "train_loss",
        "eval_loss",
        "eval_token_accuracy",
        "learning_rate",
        "peak_vram_mb",
        "elapsed_sec",
    ]
    with csv_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for row in history_rows:
            writer.writerow({k: row.get(k) for k in fieldnames})

    try:
        import matplotlib.pyplot as plt

        eval_rows = [r for r in history_rows if r.get("eval_loss") is not None]
        if not eval_rows:
            return
        epochs = [float(r["epoch"]) for r in eval_rows]
        val_losses = [float(r["eval_loss"]) for r in eval_rows]
        train_rows = [r for r in history_rows if r.get("train_loss") is not None]

        fig, ax1 = plt.subplots(figsize=(8, 4.5), dpi=140)
        if train_rows:
            ax1.plot(
                [float(r["epoch"]) for r in train_rows],
                [float(r["train_loss"]) for r in train_rows],
                marker="o",
                label="Train Loss",
                color="#4d55f5",
            )
        ax1.plot(epochs, val_losses, marker="s", label="Validation Loss", color="#f43f5e")
        ax1.set_xlabel("Epoch (Epoch 0 = Pre-Training Baseline)")
        ax1.set_ylabel("Cross-Entropy Loss (Assistant JSON Only)")
        ax1.set_title("Greenlight M10t QLoRA Convergence (Train vs. Held-Out Val)")
        ax1.grid(alpha=0.25)
        ax1.legend(loc="upper right")
        fig.tight_layout()
        fig.savefig(out_dir / "training_curves.png")
        plt.close(fig)
    except Exception:
        pass


def run_training(
    *,
    profile_name: str,
    epochs_override: int | None,
    output_dir: Path,
    train_path: Path,
    val_path: Path,
) -> dict[str, Any]:
    import torch
    from datasets import Dataset
    from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
    from transformers import (
        AutoModelForCausalLM,
        AutoTokenizer,
        BitsAndBytesConfig,
        EarlyStoppingCallback,
        Trainer,
        TrainerCallback,
        TrainingArguments,
    )

    cfg = load_yaml_file(str(DEFAULT_CONFIG))
    model_id = str(cfg.get("base_model", "Qwen/Qwen2.5-1.5B-Instruct"))
    ql_cfg = cfg["qlora"]
    tr_cfg = cfg["training"]
    hw_cfg = tr_cfg["profiles"][profile_name]

    num_epochs = int(epochs_override or tr_cfg.get("num_train_epochs", 6))
    max_seq_len = int(tr_cfg.get("max_seq_length", 768))

    if not torch.cuda.is_available():
        raise RuntimeError(
            "CUDA GPU not detected. Run on Google Colab/Kaggle T4 GPU or CUDA-enabled PyTorch."
        )

    major_cap, _ = torch.cuda.get_device_capability(0)
    use_bf16 = bool(major_cap >= 8)
    compute_dtype = torch.bfloat16 if use_bf16 else torch.float16

    output_dir.mkdir(parents=True, exist_ok=True)
    checkpoints_dir = output_dir / "checkpoints"
    adapter_dir = output_dir / "qlora_adapter"

    tokenizer = AutoTokenizer.from_pretrained(model_id, trust_remote_code=False)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    raw_train = _load_jsonl(train_path)
    raw_val = _load_jsonl(val_path)
    tok_train = [
        tokenize_and_mask_example(tokenizer, r["messages"], max_seq_len) for r in raw_train
    ]
    tok_val = [tokenize_and_mask_example(tokenizer, r["messages"], max_seq_len) for r in raw_val]

    train_ds = Dataset.from_list(tok_train)
    val_ds = Dataset.from_list(tok_val)

    bnb_cfg = BitsAndBytesConfig(
        load_in_4bit=bool(ql_cfg.get("load_in_4bit", True)),
        bnb_4bit_quant_type=str(ql_cfg.get("bnb_4bit_quant_type", "nf4")),
        bnb_4bit_use_double_quant=bool(ql_cfg.get("bnb_4bit_use_double_quant", True)),
        bnb_4bit_compute_dtype=compute_dtype,
    )
    model = AutoModelForCausalLM.from_pretrained(
        model_id,
        quantization_config=bnb_cfg,
        device_map="auto",
        trust_remote_code=False,
    )
    use_gc = bool(hw_cfg.get("gradient_checkpointing", True))
    model = prepare_model_for_kbit_training(
        model,
        use_gradient_checkpointing=use_gc,
        gradient_checkpointing_kwargs={"use_reentrant": False},
    )
    model.config.use_cache = False

    lora_cfg = LoraConfig(
        r=int(ql_cfg.get("lora_r", 16)),
        lora_alpha=int(ql_cfg.get("lora_alpha", 32)),
        lora_dropout=float(ql_cfg.get("lora_dropout", 0.05)),
        bias=str(ql_cfg.get("bias", "none")),
        task_type="CAUSAL_LM",
        target_modules=list(ql_cfg.get("target_modules", [])),
    )
    model = get_peft_model(model, lora_cfg)
    model.enable_input_require_grads()
    model.print_trainable_parameters()

    total_params = sum(p.numel() for p in model.parameters())
    trainable_params = sum(p.numel() for p in model.parameters() if p.requires_grad)

    history_rows: list[dict[str, Any]] = []
    t_start = time.perf_counter()

    class TelemetryCallback(TrainerCallback):
        def on_evaluate(
            self,
            _args: Any,
            state: Any,
            _control: Any,
            metrics: Any = None,
            **_kw: Any,
        ) -> None:
            if not metrics:
                return
            vram_mb = round(torch.cuda.max_memory_allocated(0) / (1024 * 1024), 1)
            history_rows.append(
                {
                    "epoch": round(float(metrics.get("epoch", state.epoch or 0.0)), 2),
                    "step": int(state.global_step),
                    "train_loss": None,
                    "eval_loss": round(float(metrics.get("eval_loss", 0.0)), 5),
                    "eval_token_accuracy": metrics.get("eval_token_accuracy"),
                    "learning_rate": None,
                    "peak_vram_mb": vram_mb,
                    "elapsed_sec": round(time.perf_counter() - t_start, 2),
                }
            )

        def on_log(
            self,
            _args: Any,
            state: Any,
            _control: Any,
            logs: Any = None,
            **_kw: Any,
        ) -> None:
            if not logs or "loss" not in logs:
                return
            vram_mb = round(torch.cuda.max_memory_allocated(0) / (1024 * 1024), 1)
            history_rows.append(
                {
                    "epoch": round(float(logs.get("epoch", state.epoch or 0.0)), 2),
                    "step": int(state.global_step),
                    "train_loss": round(float(logs["loss"]), 5),
                    "eval_loss": None,
                    "eval_token_accuracy": None,
                    "learning_rate": logs.get("learning_rate"),
                    "peak_vram_mb": vram_mb,
                    "elapsed_sec": round(time.perf_counter() - t_start, 2),
                }
            )

    steps_per_epoch = max(
        1,
        math.ceil(
            len(train_ds)
            / (
                int(hw_cfg["per_device_train_batch_size"])
                * int(hw_cfg["gradient_accumulation_steps"])
            )
        ),
    )

    training_args = TrainingArguments(
        output_dir=str(checkpoints_dir),
        num_train_epochs=num_epochs,
        per_device_train_batch_size=int(hw_cfg["per_device_train_batch_size"]),
        per_device_eval_batch_size=int(hw_cfg["per_device_eval_batch_size"]),
        gradient_accumulation_steps=int(hw_cfg["gradient_accumulation_steps"]),
        gradient_checkpointing=use_gc,
        gradient_checkpointing_kwargs={"use_reentrant": False},
        optim=str(hw_cfg.get("optim", "paged_adamw_8bit")),
        learning_rate=float(tr_cfg.get("learning_rate", 1.5e-4)),
        lr_scheduler_type=str(tr_cfg.get("lr_scheduler_type", "cosine")),
        warmup_ratio=float(tr_cfg.get("warmup_ratio", 0.08)),
        weight_decay=float(tr_cfg.get("weight_decay", 0.02)),
        max_grad_norm=float(tr_cfg.get("max_grad_norm", 0.3)),
        fp16=not use_bf16,
        bf16=use_bf16,
        logging_steps=max(5, steps_per_epoch // 4),
        eval_strategy="epoch",
        eval_accumulation_steps=1,
        save_strategy="epoch",
        save_total_limit=2,
        load_best_model_at_end=True,
        metric_for_best_model="eval_loss",
        greater_is_better=False,
        remove_unused_columns=False,
        report_to="none",
        seed=int(cfg.get("dataset", {}).get("seed", 42)),
    )

    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=train_ds,
        eval_dataset=val_ds,
        data_collator=ChatMLPaddingCollator(pad_token_id=int(tokenizer.pad_token_id)),
        compute_metrics=_compute_token_accuracy,
        preprocess_logits_for_metrics=_preprocess_logits_for_metrics,
        callbacks=[
            TelemetryCallback(),
            EarlyStoppingCallback(
                early_stopping_patience=int(tr_cfg.get("early_stopping_patience", 2))
            ),
        ],
    )

    # Record Epoch 0 Pre-Training Baseline Metrics BEFORE fine-tuning starts
    torch.cuda.reset_peak_memory_stats(0)
    pre_eval = trainer.evaluate()
    if history_rows:
        history_rows[-1]["epoch"] = 0.0

    train_out = trainer.train()
    post_eval = trainer.evaluate()

    model.save_pretrained(str(adapter_dir))
    tokenizer.save_pretrained(str(adapter_dir))
    _save_training_plots(history_rows, output_dir)

    summary = {
        "base_model": model_id,
        "profile": profile_name,
        "gpu_name": torch.cuda.get_device_name(0),
        "epochs_configured": num_epochs,
        "train_rows": len(raw_train),
        "val_rows": len(raw_val),
        "total_parameters": total_params,
        "trainable_parameters": trainable_params,
        "trainable_pct": round((trainable_params / max(1, total_params)) * 100.0, 3),
        "before_training": {
            "val_loss": round(float(pre_eval["eval_loss"]), 5),
            "val_token_accuracy": pre_eval.get("eval_token_accuracy"),
        },
        "after_training": {
            "best_val_loss": round(float(post_eval["eval_loss"]), 5),
            "best_val_token_accuracy": post_eval.get("eval_token_accuracy"),
            "final_train_loss": round(float(train_out.training_loss), 5),
            "total_runtime_sec": round(time.perf_counter() - t_start, 2),
            "peak_vram_mb": round(torch.cuda.max_memory_allocated(0) / (1024 * 1024), 1),
        },
        "history": history_rows,
    }
    (output_dir / "training_metrics.json").write_text(
        json.dumps(summary, indent=2) + "\n",
        encoding="utf-8",
    )
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Train QLoRA M10 scorer with Before/After metrics")
    parser.add_argument(
        "--profile",
        choices=["t4", "laptop-4gb"],
        default="t4",
        help="Hardware preset from jobs/finetune/config.yaml",
    )
    parser.add_argument("--epochs", type=int, default=None, help="Override epoch count (default 6)")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--train-path", type=Path, default=FINETUNE_DIR / "data" / "train.jsonl")
    parser.add_argument("--val-path", type=Path, default=FINETUNE_DIR / "data" / "val.jsonl")
    args = parser.parse_args()

    res = run_training(
        profile_name=args.profile,
        epochs_override=args.epochs,
        output_dir=args.output_dir,
        train_path=args.train_path,
        val_path=args.val_path,
    )
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
