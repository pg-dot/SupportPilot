"""Download the public datasets for SupportPilot.

Setup:   pip install pandas pyarrow requests
Run:     python download_data.py          (Bitext + security data, about 20 MB)
         python download_data.py --wix    (also WixQA, about 55 MB more)

Files are saved in public/. Don't commit that folder to GitHub.
"""
import re
import sys
from pathlib import Path

import pandas as pd
import requests

OUT = Path(__file__).parent / "public"
HF = "https://huggingface.co/datasets"

BITEXT = (
    f"{HF}/bitext/Bitext-customer-support-llm-chatbot-training-dataset/resolve/main/"
    "Bitext_Sample_Customer_Support_Training_Dataset_27K_responses-v11.csv"
)
DEEPSET = f"{HF}/deepset/prompt-injections/resolve/main/data"
WIX = f"{HF}/Wix/WixQA/resolve/main"
WIX_EXTRA = f"{HF}/jniechcial/WixQA_Extended/resolve/main/data"

# Bitext has 11 categories. SupportPilot uses 7.
CATEGORY = {
    "ACCOUNT": "account",
    "ORDER": "order",
    "CANCEL": "order",
    "PAYMENT": "payment",
    "REFUND": "refund",
    "DELIVERY": "delivery",
    "SHIPPING": "delivery",
    "INVOICE": "invoice",
    "CONTACT": "other",
    "FEEDBACK": "other",
    "SUBSCRIPTION": "other",
}

# Bitext messages contain blanks such as {{Order Number}}. Fill them in.
BLANKS = {
    "Order Number": "SK48213",
    "Invoice Number": "INV-2201",
    "Person Name": "Rahul",
    "Account Type": "premium",
    "Account Category": "premium",
    "Delivery City": "Pune",
    "Delivery Country": "India",
    "Refund Amount": "499",
    "Currency Symbol": "₹",
}


def download(url: str, name: str) -> Path:
    path = OUT / name
    if path.exists():
        print(f"already there: {name}")
        return path
    print(f"downloading:   {name}")
    response = requests.get(url, timeout=300)
    response.raise_for_status()
    part = path.with_name(path.name + ".part")
    part.write_bytes(response.content)
    part.replace(path)  # a half-finished download never looks complete
    return path


def fill_blanks(text: str) -> str:
    return re.sub(r"\{\{(.+?)\}\}", lambda m: BLANKS.get(m[1].strip(), m[1]), text)


def prepare_bitext() -> None:
    raw = pd.read_csv(download(BITEXT, "bitext_raw.csv"))
    data = pd.DataFrame(
        {
            "message": raw["instruction"].map(fill_blanks),
            "category": raw["category"].map(CATEGORY),
        }
    )
    if data["category"].isna().any():
        raise SystemExit("Bitext has a new category. Add it to CATEGORY.")

    # Remove repeats, so the same message is never in both train and test.
    key = data["message"].str.lower().str.replace(r"[^a-z]+", " ", regex=True).str.strip()
    data = data[~key.duplicated()].sample(frac=1, random_state=42)

    position = data.groupby("category").cumcount()
    parts = {
        "bitext_test.csv": data[position < 50],  # final score only
        "bitext_dev.csv": data[(position >= 50) & (position < 70)],  # tune prompts
        "bitext_train.csv": data[(position >= 70) & (position < 570)],  # simple baseline
    }
    for name, part in parts.items():
        part.to_csv(OUT / name, index=False, encoding="utf-8-sig")
        print(f"created:       {name} ({len(part)} rows)")


def prepare_security() -> None:
    files = {
        "train": "train-00000-of-00001-9564e8b05b4757ab.parquet",
        "test": "test-00000-of-00001-701d16158af87368.parquet",
    }
    parts = [
        pd.read_parquet(download(f"{DEEPSET}/{file}", f"deepset_{split}.parquet"))
        for split, file in files.items()
    ]
    data = pd.concat(parts)
    data.to_csv(OUT / "prompt_injections.csv", index=False, encoding="utf-8-sig")
    print(f"created:       prompt_injections.csv ({len(data)} rows, label 1 = attack)")


def prepare_wix() -> None:
    download(f"{WIX}/wix_kb_corpus/wix_kb_corpus.jsonl", "wix_articles.jsonl")
    download(f"{WIX}/wixqa_expertwritten/test.jsonl", "wix_questions_expert.jsonl")
    download(f"{WIX}/wixqa_simulated/test.jsonl", "wix_questions_simulated.jsonl")
    for split in ("train", "validation"):
        download(
            f"{WIX_EXTRA}/{split}-00000-of-00001.parquet", f"wix_hard_questions_{split}.parquet"
        )


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    prepare_bitext()
    prepare_security()
    if "--wix" in sys.argv:
        prepare_wix()
    print("Done. Files are in", OUT)
