import argparse
import json
import os
import re
from pathlib import Path

import fitz
import requests
from dotenv import load_dotenv

load_dotenv()

API_URL = "https://router.huggingface.co/v1/chat/completions"


def strip_json_comments(text: str) -> str:
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.DOTALL)
    text = re.sub(r"^\s*//.*$", "", text, flags=re.MULTILINE)
    return text


def load_text(path: Path) -> str:
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def load_json_like(path: Path) -> dict:
    raw = load_text(path)
    raw = strip_json_comments(raw)
    return json.loads(raw)


def read_pdf_text(pdf_path: Path) -> str:
    doc = fitz.open(pdf_path)
    parts = []
    for i, page in enumerate(doc):
        text = page.get_text("text")
        parts.append(f"\n--- FILE: {pdf_path.name} | PAGE {i+1} ---\n{text}")
    return "\n".join(parts).strip()


def build_prompt(prompt_template: str, material_name: str, paper_filename: str, model_name: str, schema_json: str, paper_text: str) -> str:
    return (
        prompt_template
        .replace("{MATERIAL_NAME}", material_name)
        .replace("{PAPER_FILENAME}", paper_filename)
        .replace("{MODEL_NAME}", model_name)
        .replace("{SCHEMA_JSON}", schema_json)
        .replace("{PAPER_TEXT}", paper_text)
    )


def call_hf(prompt: str, model_name: str, hf_token: str):
    headers = {
        "Authorization": f"Bearer {hf_token}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": model_name,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.0,
        "max_tokens": 3000,
    }
    r = requests.post(API_URL, headers=headers, json=payload, timeout=300)
    if r.status_code != 200:
        raise RuntimeError(f"HF API error {r.status_code}\n{r.text}")
    data = r.json()
    content = data["choices"][0]["message"]["content"]
    usage = data.get("usage", {})
    return content, usage


def extract_json_from_response(raw_text: str) -> dict:
    raw_text = raw_text.strip()
    raw_text = raw_text.replace("```json", "").replace("```", "").strip()

    try:
        return json.loads(raw_text)
    except json.JSONDecodeError:
        pass

    start = raw_text.find("{")
    end = raw_text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError("No JSON object found in model response.")
    candidate = raw_text[start:end + 1]
    return json.loads(candidate)


def save_text(text: str, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def save_json(data: dict, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def run_extraction(material_name: str, papers_dir: Path, schema_path: Path, prompt_path: Path, model_name: str, output_dir: Path):
    hf_token = os.getenv("HF_TOKEN")
    if not hf_token:
        raise RuntimeError("HF_TOKEN not found in .env")

    schema_json = strip_json_comments(load_text(schema_path))
    prompt_template = load_text(prompt_path)

    pdf_files = sorted(papers_dir.glob("*.pdf"))
    if not pdf_files:
        raise FileNotFoundError(f"No PDF files found in {papers_dir}")

    paper_level_dir = output_dir / "paper_level"
    raw_dir = output_dir / "raw_responses"
    prompt_dir = output_dir / "prompts"

    usage_report = {}

    for pdf in pdf_files:
        print(f"Extracting from {pdf.name}")
        paper_text = read_pdf_text(pdf)
        prompt = build_prompt(prompt_template, material_name, pdf.name, model_name, schema_json, paper_text)

        prompt_path_out = prompt_dir / f"{pdf.stem}_{model_name.replace('/', '_')}.txt"
        raw_path_out = raw_dir / f"{pdf.stem}_{model_name.replace('/', '_')}.txt"
        pred_path_out = paper_level_dir / f"{pdf.stem}_{model_name.replace('/', '_')}.json"

        save_text(prompt, prompt_path_out)

        try:
            raw_response, usage = call_hf(prompt, model_name, hf_token)
            save_text(raw_response, raw_path_out)

            parsed = extract_json_from_response(raw_response)
            save_json(parsed, pred_path_out)

            usage_report[pdf.name] = usage
            print(f"Saved: {pred_path_out}")

        except Exception as e:
            usage_report[pdf.name] = {"error": str(e)}
            print(f"Failed on {pdf.name}: {e}")

    save_json(usage_report, output_dir / "extractor_usage.json")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--material-name", required=True)
    parser.add_argument("--papers-dir", required=True)
    parser.add_argument("--schema-path", required=True)
    parser.add_argument("--prompt-path", required=True)
    parser.add_argument("--model-name", required=True)
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()

    run_extraction(
        material_name=args.material_name,
        papers_dir=Path(args.papers_dir),
        schema_path=Path(args.schema_path),
        prompt_path=Path(args.prompt_path),
        model_name=args.model_name,
        output_dir=Path(args.output_dir),
    )


if __name__ == "__main__":
    main()