# MatScout: Full Setup & Usage Guide

This document contains EVERYTHING needed to set up, run, and understand the pipeline.

---

## 1. Overview

MatScout extracts structured material properties from research papers.

Pipeline stages:
1. Extractor (paper-level JSONs)
2. Validator (merge + check)
3. Repair (fix missing/incomplete)

---

## 2. Clone Repository

SSH:
```
git clone git@github.com:ehs9nino/matscout.git
```

HTTPS:
```
git clone https://github.com/ehs9nino/matscout.git
cd matscout

```


---

## 3. Create Virtual Environment

Linux / WSL:
```
python3 -m venv .venv
source .venv/bin/activate
```

Windows:
```
python -m venv .venv
.venv\Scripts\activate
```
---

## 4. Install Requirements
```
pip install --upgrade pip
pip install -r requirements.txt
```
If missing:
pip install pymupdf requests python-dotenv

---

## 5. .env.example
```
Create file:

.env.example

Content:

HF_TOKEN=your_huggingface_token_here

Then:

cp .env.example .env
```
---

## 6. Project Structure

```bash
matscout/
├── materials/
│   └── bulk/Silicon/
│       ├── papers/
│       ├── ground_truth/
│       └── output/
├── pipelines/
├── prompts/
├── schemas/
├── requirements.txt
└── .env
```

---

## 7. Run FULL Pipeline
```
python pipelines/run_material_pipeline.py \
  --material-name Silicon \
  --papers-dir materials/bulk/Silicon/papers \
  --schema-path schemas/bulk_schema.json \
  --ground-truth materials/bulk/Silicon/ground_truth/true_labels.json \
  --extractor-prompt prompts/extractor_bulk_v3.txt \
  --repair-prompt prompts/repair_bulk.txt \
  --model-name Qwen/Qwen2.5-72B-Instruct \
  --output-dir materials/bulk/Silicon/output
```
---

## 8. Outputs

```
output/
├── paper_level/
├── extractor_output.json
├── validation_report.json
├── repaired_output.json
├── extractor_usage.json
├── repair_usage.json
```
---

## 9. Run Steps Manually

Extraction:
python pipelines/run_extraction.py ...

Validation:
python pipelines/validate_predictions.py ...

Repair:
python pipelines/repair_predictions.py ...

---


## 10. Evaluation

After running the full pipeline, evaluate extractor and repaired outputs against ground truth.

### Run evaluation

```bash
python pipelines/evaluate_outputs.py \
  --ground-truth materials/bulk/Silicon/ground_truth/true_labels.json \
  --extractor-output materials/bulk/Silicon/output/extractor_output.json \
  --repaired-output materials/bulk/Silicon/output/repaired_output.json \
  --report-output materials/bulk/Silicon/output/evaluation_report.json
```

### Output

This creates:

```text
materials/bulk/Silicon/output/evaluation_report.json
```

### Current evaluation metrics

The current development branch uses **schema-completeness metrics**:

- `ground_truth_property_count`  
  Number of properties expected in the ground truth.

- `prediction_property_count`  
  Number of properties present in the pipeline output.

- `complete_property_count`  
  Number of properties whose required fields are filled according to the current validation logic.

- `property_coverage`  
  Fraction of complete properties relative to the ground truth.

- `complete_properties`  
  Properties counted as complete.

- `incomplete_properties`  
  Properties present but missing required values.

- `missing_properties`  
  Properties absent from the prediction.

- `extra_properties`  
  Properties predicted but not expected by the ground truth.

### Improvement metrics

The evaluation also reports:

- `improvement_in_complete_properties`
- `improvement_in_coverage`

These compare repaired output against extractor output.

### Important note

This evaluation currently measures **structural/schema completeness**, not full scientific correctness of every extracted value. It is intended for pipeline debugging and development-stage comparison.

## 11. Notes

- Uses paper-level extraction (avoids token limits)
- HF API may throw 504 errors → rerun
- Repair improves missing fields
- Ground truth is separate from pipeline output

---

## 12. Status

✔ End-to-end pipeline working  

---

## 13. Future Work

- Better normalization
- Stronger models
- Evaluation metrics
- Retry logic
