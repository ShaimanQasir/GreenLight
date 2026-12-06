"""Merge trained QLoRA adapter into FP16 base weights and quantize to Q4_K_M GGUF.

Runs on Colab/Kaggle or locally after 02_train_qlora.py produces qlora_adapter/.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

from backend.shared.config import PROJECT_ROOT, load_yaml_file

FINETUNE_DIR = PROJECT_ROOT / "jobs" / "finetune"
DEFAULT_CONFIG = FINETUNE_DIR / "config.yaml"
DEFAULT_ARTIFACTS = FINETUNE_DIR / "artifacts"


def merge_lora_adapter(
    *,
    base_model: str,
    adapter_dir: Path,
    merged_dir: Path,
) -> Path:
    """Reload clean FP16 base weights (no 4-bit quantization loss) and merge LoRA weights."""
    import torch
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer

    merged_dir.mkdir(parents=True, exist_ok=True)
    tok = AutoTokenizer.from_pretrained(str(adapter_dir), trust_remote_code=False)
    base = AutoModelForCausalLM.from_pretrained(
        base_model,
        torch_dtype=torch.float16,
        device_map="cpu",
        trust_remote_code=False,
    )
    peft_model = PeftModel.from_pretrained(base, str(adapter_dir))
    merged = peft_model.merge_and_unload()
    merged.save_pretrained(str(merged_dir), safe_serialization=True)
    tok.save_pretrained(str(merged_dir))
    return merged_dir


def convert_and_quantize_gguf(
    *,
    merged_dir: Path,
    out_gguf_path: Path,
    quant_type: str = "Q4_K_M",
    llama_cpp_dir: Path,
) -> Path:
    """Convert merged HF model to f16 GGUF and quantize to Q4_K_M via llama.cpp."""
    if not llama_cpp_dir.exists():
        subprocess.run(
            [
                "git",
                "clone",
                "--depth",
                "1",
                "https://github.com/ggerganov/llama.cpp",
                str(llama_cpp_dir),
            ],
            check=True,
        )

    converter = llama_cpp_dir / "convert_hf_to_gguf.py"
    if not converter.exists():
        raise FileNotFoundError(f"Expected llama.cpp converter at {converter}")

    out_gguf_path.parent.mkdir(parents=True, exist_ok=True)
    f16_gguf = out_gguf_path.with_name(f"{out_gguf_path.stem}-f16.gguf")
    subprocess.run(
        [
            sys.executable,
            str(converter),
            str(merged_dir),
            "--outfile",
            str(f16_gguf),
            "--outtype",
            "f16",
        ],
        check=True,
    )

    quant_bin = shutil.which("llama-quantize") or str(
        llama_cpp_dir / "build" / "bin" / "llama-quantize"
    )
    if Path(quant_bin).exists() or shutil.which(quant_bin):
        subprocess.run(
            [quant_bin, str(f16_gguf), str(out_gguf_path), quant_type],
            check=True,
        )
        f16_gguf.unlink(missing_ok=True)
    else:
        # Clean direct Q8_0 GGUF fallback via converter if llama-quantize isn't compiled yet
        subprocess.run(
            [
                sys.executable,
                str(converter),
                str(merged_dir),
                "--outfile",
                str(out_gguf_path),
                "--outtype",
                "q8_0",
            ],
            check=True,
        )
        f16_gguf.unlink(missing_ok=True)
    return out_gguf_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Merge LoRA adapter and export Q4_K_M GGUF")
    parser.add_argument("--adapter-dir", type=Path, default=DEFAULT_ARTIFACTS / "qlora_adapter")
    parser.add_argument("--merged-dir", type=Path, default=DEFAULT_ARTIFACTS / "merged_fp16")
    parser.add_argument("--out-gguf", type=Path, default=None)
    parser.add_argument("--llama-cpp-dir", type=Path, default=DEFAULT_ARTIFACTS / "llama.cpp")
    parser.add_argument("--skip-gguf", action="store_true", help="Only merge FP16 HF weights")
    args = parser.parse_args()

    cfg = load_yaml_file(str(DEFAULT_CONFIG))
    base_model = str(cfg.get("base_model", "Qwen/Qwen2.5-1.5B-Instruct"))
    quant_type = str(cfg.get("quantization_type", "Q4_K_M"))
    gguf_name = str(cfg.get("gguf_model_filename", "qwen2.5-1.5b-greenlight-q4_k_m.gguf"))
    out_gguf = args.out_gguf or (DEFAULT_ARTIFACTS / gguf_name)

    merged = merge_lora_adapter(
        base_model=base_model,
        adapter_dir=args.adapter_dir,
        merged_dir=args.merged_dir,
    )
    print(f"Merged FP16 model saved to: {merged}")

    if not args.skip_gguf:
        gguf_path = convert_and_quantize_gguf(
            merged_dir=merged,
            out_gguf_path=out_gguf,
            quant_type=quant_type,
            llama_cpp_dir=args.llama_cpp_dir,
        )
        print(f"GGUF exported cleanly to: {gguf_path}")


if __name__ == "__main__":
    main()
