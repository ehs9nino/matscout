import argparse
import sys
from pathlib import Path

CURRENT_DIR = Path(__file__).resolve().parent
if str(CURRENT_DIR) not in sys.path:
    sys.path.append(str(CURRENT_DIR))

from run_extraction import run_extraction
from validate_predictions import run_validation
from repair_predictions import run_repair


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--material-name", required=True)
    parser.add_argument("--papers-dir", required=True)
    parser.add_argument("--schema-path", required=True)
    parser.add_argument("--ground-truth", required=True)
    parser.add_argument("--extractor-prompt", required=True)
    parser.add_argument("--repair-prompt", required=True)
    parser.add_argument("--model-name", required=True)
    parser.add_argument("--output-dir", required=True)

    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    paper_level_dir = output_dir / "paper_level"
    merged_output = output_dir / "extractor_output.json"
    validation_report = output_dir / "validation_report.json"
    repaired_output = output_dir / "repaired_output.json"

    # 1. Extract paper-level JSONs
    run_extraction(
        args.material_name,
        Path(args.papers_dir),
        Path(args.schema_path),
        Path(args.extractor_prompt),
        args.model_name,
        output_dir,
    )

    # 2. Merge + validate
    run_validation(
        Path(args.ground_truth),
        paper_level_dir,
        merged_output,
        validation_report,
    )

    # 3. Repair merged result
    run_repair(
        args.material_name,
        Path(args.papers_dir),
        Path(args.schema_path),
        Path(args.repair_prompt),
        merged_output,
        validation_report,
        repaired_output,
        output_dir,
        args.model_name,
    )

    print("\nPipeline finished.")
    print(f"Extractor output: {merged_output}")
    print(f"Validation report: {validation_report}")
    print(f"Repaired output: {repaired_output}")


if __name__ == "__main__":
    main()