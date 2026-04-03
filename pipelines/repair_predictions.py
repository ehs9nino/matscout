import argparse
import copy
import json
import os
import re
from pathlib import Path

import fitz
import requests
from dotenv import load_dotenv

load_dotenv()

API_URL = "https://router.huggingface.co/v1/chat/completions"



PROPERTY_KEYWORDS = {
    # shared / bulk-compatible
    "band_gap_energy": ["band gap", "Eg", "indirect gap", "direct gap"],
    "static_permittivity": ["static permittivity", "dielectric constant", "permittivity", "epsilon"],
    "high_frequency_permittivity": ["high-frequency permittivity", "dielectric constant", "permittivity", "epsilon"],
    "refractive_index": ["refractive index", "index of refraction", "optical constants", "n ="],
    "absorption_coefficient": ["absorption coefficient", "optical absorption", "absorbance", "absorption"],
    "dc_electrical_conductivity": [
        "electrical conductivity", "dc conductivity", "conductivity",
        "sheet resistance", "carrier mobility", "four point probe"
    ],
    "decomposition_temperature": ["decomposition", "decompose", "thermal decomposition"],
    "thermal_conductivity": ["thermal conductivity", "kappa", "heat conduction"],
    "heat_capacity": ["heat capacity", "specific heat", "Cp", "Cv"],
    "linear_thermal_expansion": ["thermal expansion", "linear thermal expansion", "expansion coefficient", "LTEC", "alpha"],

    # bulk-only legacy support
    "density": ["density"],
    "melting_temperature": ["melting point", "melting temperature", "Tm"],
    "elastic_tensor": ["elastic tensor", "elastic constants", "C11", "C12", "C44", "stiffness tensor"],
    "hardness": ["hardness", "Mohs", "microhardness", "Vickers"],

    # 2D-specific
    "number_of_layers": ["monolayer", "bilayer", "few-layer", "number of layers", "single layer"],
    "effective_thickness_used": ["thickness", "effective thickness", "interlayer spacing", "layer thickness"],
    "areal_mass_density": ["areal mass density", "surface mass density", "mass per unit area"],
    "youngs_modulus_2D": ["young's modulus", "youngs modulus", "in-plane stiffness", "2D modulus", "elastic modulus"]
}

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


def save_json(data: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def save_text(text: str, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def read_pdf_pages(pdf_path: Path):
    doc = fitz.open(pdf_path)
    pages = []
    for i, page in enumerate(doc):
        text = page.get_text("text")
        pages.append((i + 1, text))
    return pages




def gather_relevant_text(papers_dir: Path, target_properties: list[str]) -> str:
    collected = []

    for prop in target_properties:
        keywords = PROPERTY_KEYWORDS.get(prop, [prop.replace("_", " ")])
        pages_found = 0

        for pdf in sorted(papers_dir.glob("*.pdf")):
            for page_no, text in read_pdf_pages(pdf):
                lower = text.lower()

                matched_kw = None
                for kw in keywords:
                    idx = lower.find(kw.lower())
                    if idx != -1:
                        matched_kw = kw
                        start = max(0, idx - 700)
                        end = min(len(text), idx + 1100)
                        snippet = text[start:end]
                        block = f"\n--- PROPERTY: {prop} | FILE: {pdf.name} | PAGE {page_no} | KEYWORD: {matched_kw} ---\n{snippet}"
                        collected.append(block)
                        pages_found += 1
                        break

                if pages_found >= 2:
                    break

            if pages_found >= 2:
                break

    return "\n".join(collected)

def build_prompt(prompt_template, material_name, model_name, schema_json, current_json, validator_report, paper_text):
    return (
        prompt_template
        .replace("{MATERIAL_NAME}", material_name)
        .replace("{MODEL_NAME}", model_name)
        .replace("{SCHEMA_JSON}", schema_json)
        .replace("{CURRENT_JSON}", current_json)
        .replace("{VALIDATOR_REPORT}", validator_report)
        .replace("{PAPER_TEXT}", paper_text)
    )


def call_hf(prompt, model_name, hf_token):
    headers = {
        "Authorization": f"Bearer {hf_token}",
        "Content-Type": "application/json",
    }

    payload = {
        "model": model_name,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.0,
        "max_tokens": 2000,
    }

    r = requests.post(API_URL, headers=headers, json=payload, timeout=300)

    if r.status_code != 200:
        raise RuntimeError(f"HF API error {r.status_code}\n{r.text}")

    data = r.json()
    return data["choices"][0]["message"]["content"], data.get("usage", {})


def extract_json_from_response(raw_text):
    raw_text = raw_text.replace("```json", "").replace("```", "").strip()

    try:
        return json.loads(raw_text)
    except Exception:
        start = raw_text.find("{")
        end = raw_text.rfind("}")
        return json.loads(raw_text[start:end + 1])


def deep_merge_value(old, new):
    if new is None:
        return old

    if isinstance(old, dict) and isinstance(new, dict):
        merged = copy.deepcopy(old)
        for k, v in new.items():
            if k in merged:
                merged[k] = deep_merge_value(merged[k], v)
            else:
                merged[k] = v
        return merged

    if isinstance(old, list) and isinstance(new, list):
        # for matrices like C_voigt: if new is entirely null, keep old
        def all_null(lst):
            flat = []
            for item in lst:
                if isinstance(item, list):
                    flat.extend(item)
                else:
                    flat.append(item)
            return all(x is None for x in flat)

        if all_null(new):
            return old
        return new

    return new


def merge_repair(current, repaired_partial):
    current_map = {p["property"]: p for p in current.get("properties", []) if "property" in p}

    for repaired_prop in repaired_partial.get("properties", []):
        prop_name = repaired_prop.get("property")
        if not prop_name:
            continue

        if prop_name not in current_map:
            current_map[prop_name] = repaired_prop
        else:
            current_map[prop_name] = deep_merge_value(current_map[prop_name], repaired_prop)

    current["properties"] = list(current_map.values())
    return current


def run_repair(material_name, papers_dir, schema_path, prompt_path, merged_input, report_input, repaired_output, output_dir, model_name):
    hf_token = os.getenv("HF_TOKEN")
    if not hf_token:
        raise RuntimeError("HF_TOKEN not found in .env")

    current_json = load_json_like(merged_input)
    report = load_json_like(report_input)

    missing = report.get("missing_properties", [])
    incomplete = list(report.get("incomplete_properties", {}).keys())
    target = sorted(set(missing + incomplete))

    if not target:
        save_json(current_json, repaired_output)
        save_json({"note": "No missing or incomplete properties to repair."}, output_dir / "repair_usage.json")
        print("No repair needed")
        return

    schema_json = strip_json_comments(load_text(schema_path))
    prompt_template = load_text(prompt_path)
    relevant_text = gather_relevant_text(papers_dir, target)

    prompt = build_prompt(
        prompt_template,
        material_name,
        model_name,
        schema_json,
        json.dumps(current_json, indent=2, ensure_ascii=False),
        json.dumps(report, indent=2, ensure_ascii=False),
        relevant_text
    )

    save_text(prompt, output_dir / "repair_prompt.txt")

    raw, usage = call_hf(prompt, model_name, hf_token)

    save_text(raw, output_dir / "repair_raw_response.txt")

    repaired_partial = extract_json_from_response(raw)

    final_json = merge_repair(current_json, repaired_partial)

    save_json(final_json, repaired_output)
    save_json(usage, output_dir / "repair_usage.json")

    print("Repair completed for:", target)


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--material-name", required=True)
    parser.add_argument("--papers-dir", required=True)
    parser.add_argument("--schema-path", required=True)
    parser.add_argument("--prompt-path", required=True)
    parser.add_argument("--merged-input", required=True)
    parser.add_argument("--report-input", required=True)
    parser.add_argument("--repaired-output", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--model-name", required=True)

    args = parser.parse_args()

    run_repair(
        args.material_name,
        Path(args.papers_dir),
        Path(args.schema_path),
        Path(args.prompt_path),
        Path(args.merged_input),
        Path(args.report_input),
        Path(args.repaired_output),
        Path(args.output_dir),
        args.model_name
    )


if __name__ == "__main__":
    main()