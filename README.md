MatScout: Literature-to-Database Materials Pipeline
===================================================

MatScout is a materials property extraction pipeline that converts scientific papers into structured JSON records for downstream analysis and evaluation.

The current development branch supports both:

-   **Bulk materials**

-   **2D materials**

The pipeline is designed around a lightweight multi-agent workflow:

1.  **Extraction** --- paper-level property extraction into structured JSON

2.  **Validation** --- schema-based checking of missing or incomplete fields

3.  **Repair** --- targeted correction of incomplete outputs

4.  **Evaluation** --- comparison against manually constructed ground truth

* * * * *

1\. Repository Setup
--------------------

### Clone repository

SSH:

```
git clone git@github.com:ehs9nino/matscout.git
cd matscout

```

HTTPS:

```
git clone https://github.com/ehs9nino/matscout.git
cd matscout

```

* * * * *

2\. Create Virtual Environment
------------------------------

### Linux / WSL

```
python3 -m venv .venv
source .venv/bin/activate

```

### Windows

```
python -m venv .venv
.venv\Scripts\activate

```

* * * * *

3\. Install Dependencies
------------------------

```
pip install --upgrade pip
pip install -r requirements.txt

```

* * * * *

4\. Environment Variables
-------------------------

Create `.env`:

```
HF_TOKEN=your_huggingface_token_here

```

* * * * *

5\. Project Structure
---------------------

```
matscout/
├── materials/
│   ├── bulk/
│   │   └── Silicon/
│   │       ├── papers/
│   │       ├── ground_truth/
│   │       └── output/
│   └── 2d/
│       └── Graphene/
│           ├── papers/
│           ├── ground_truth/
│           └── output/
├── pipelines/
├── prompts/
├── schemas/
├── requirements.txt
└── .env

```

* * * * *

6\. Supported Schemas
---------------------

-   `schemas/bulk_schema.json`

-   `schemas/2d_schema.json`

* * * * *

7\. Run Full Pipeline
---------------------

### Bulk example

```
python pipelines/run_material_pipeline.py\
  --material-name Silicon\
  --papers-dir materials/bulk/Silicon/papers\
  --schema-path schemas/bulk_schema.json\
  --ground-truth materials/bulk/Silicon/ground_truth/true_labels.json\
  --extractor-prompt prompts/extractor_bulk_v3.txt\
  --repair-prompt prompts/repair_bulk.txt\
  --model-name Qwen/Qwen2.5-72B-Instruct\
  --output-dir materials/bulk/Silicon/output

```

### 2D example

```
python pipelines/run_material_pipeline.py\
  --material-name Graphene\
  --papers-dir materials/2d/Graphene/papers\
  --schema-path schemas/2d_schema.json\
  --ground-truth materials/2d/Graphene/ground_truth/true_labels.json\
  --extractor-prompt prompts/extractor_2d_v1.txt\
  --repair-prompt prompts/repair_2d.txt\
  --model-name Qwen/Qwen2.5-72B-Instruct\
  --output-dir materials/2d/Graphene/output

```

* * * * *

8\. Outputs
-----------

```
output/
├── extractor_output.json
├── validation_report.json
├── repaired_output.json
├── evaluation_report.json
├── extractor_usage.json
├── repair_usage.json
├── paper_level/
├── raw_responses/
└── prompts/

```

* * * * *

9\. Manual Steps
----------------

Extraction:

```
python pipelines/run_extraction.py ...

```

Validation:

```
python pipelines/validate_predictions.py ...

```

Repair:

```
python pipelines/repair_predictions.py ...

```

Evaluation:

```
python pipelines/evaluate_outputs.py\
  --ground-truth materials/bulk/Silicon/ground_truth/true_labels.json\
  --extractor-output materials/bulk/Silicon/output/extractor_output.json\
  --repaired-output materials/bulk/Silicon/output/repaired_output.json\
  --report-output materials/bulk/Silicon/output/evaluation_report.json

```

* * * * *

10\. Evaluation Metrics
-----------------------

The pipeline evaluates **structural completeness**, not exact scientific correctness.

Metrics include:

-   property coverage

-   complete properties

-   incomplete properties

-   missing properties

-   improvement after repair

Additional notebook analysis includes:

-   material-level comparison

-   collective heatmaps

-   property difficulty analysis

-   repair effectiveness

* * * * *

11\. Notes
----------

-   Uses paper-level extraction to avoid token limits

-   HF API may return 504 → rerun

-   Repair improves missing fields

-   Ground truth is separate from pipeline outputs

* * * * *

12\. Status
-----------

✔ End-to-end pipeline working\
✔ Bulk + 2D support\
✔ Multi-material evaluation\
✔ Heatmap-based analysis

* * * * *

13\. Future Work
----------------

-   better normalization

-   stronger models

-   value-level evaluation

-   retry logic

-   larger benchmarks