"""TURNA LoRA adaptörünü Hugging Face'e yükler. Varsayılan: dry-run (ağa yazmaz).

Kullanım:
    python scripts/upload_turna_lora.py                 # dry-run
    python scripts/upload_turna_lora.py --yes           # gerçek yükleme (özel depo)
Token .env içindeki HF_WRITE_TOKEN'dan okunur; asla yazdırılmaz.
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ADAPTER_DIR = ROOT / "models" / "turna-m3-lora"
# Yalnız bu dosyalar yüklenir (tokenizer taban modelden gelir ama adaptörle birlikte kaydedilmiştir).
ALLOWED_FILES = (
    "README.md",
    "adapter_config.json",
    "adapter_model.safetensors",
    "special_tokens_map.json",
    "tokenizer.json",
    "tokenizer_config.json",
    "training_metrics.json",
)
REPO_SUFFIX = "turna-tr-ad-compress-lora"


def select_files(adapter_dir: Path) -> list[Path]:
    return [adapter_dir / n for n in ALLOWED_FILES if (adapter_dir / n).is_file()]


def license_is_todo(readme: Path) -> bool:
    m = re.search(r"^license:\s*(.+?)\s*$", readme.read_text(encoding="utf-8"), re.M)
    return m is None or m.group(1).strip().upper().startswith("TODO")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo-id", default=None, help="varsayılan: <kullanıcı>/" + REPO_SUFFIX)
    ap.add_argument("--public", action="store_true", help="herkese açık depo (varsayılan özel)")
    ap.add_argument("--yes", action="store_true", help="gerçek yüklemeyi yap (yoksa dry-run)")
    ap.add_argument("--adapter-dir", type=Path, default=ADAPTER_DIR)
    args = ap.parse_args(argv)

    from dotenv import load_dotenv
    from huggingface_hub import HfApi

    import truststore

    truststore.inject_into_ssl()  # kurumsal/Windows sertifika deposu (turna_compress ile aynı yama)
    load_dotenv(ROOT / ".env")
    token = os.environ.get("HF_WRITE_TOKEN", "").strip()
    if not token:
        print("HF_WRITE_TOKEN .env içinde yok.", file=sys.stderr)
        return 2

    files = select_files(args.adapter_dir)
    if not any(f.name == "adapter_model.safetensors" for f in files) or not (args.adapter_dir / "README.md").is_file():
        print("adapter_model.safetensors veya README.md eksik.", file=sys.stderr)
        return 2

    api = HfApi(token=token)
    repo_id = args.repo_id or f"{api.whoami()['name']}/{REPO_SUFFIX}"  # whoami salt okuma
    private = not args.public

    print(f"repo-id : {repo_id} ({'özel' if private else 'herkese açık'})")
    for f in files:
        print(f"  {f.name}  {f.stat().st_size / 1024:.1f} KB")

    if not args.yes:
        print("DRY-RUN: ağa yazılmadı. Yüklemek için --yes.")
        return 0
    if license_is_todo(args.adapter_dir / "README.md"):
        print("README'de license hâlâ TODO; yükleme reddedildi.", file=sys.stderr)
        return 3

    api.create_repo(repo_id, private=private, exist_ok=True)
    api.upload_folder(
        repo_id=repo_id,
        folder_path=str(args.adapter_dir),
        allow_patterns=list(ALLOWED_FILES),
        commit_message="TURNA LoRA adaptörü ve model kartı",
    )
    print("Yüklendi:", repo_id)
    return 0


if __name__ == "__main__":
    sys.exit(main())
