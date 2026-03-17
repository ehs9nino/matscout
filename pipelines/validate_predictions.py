import argparse
import json
import re
from pathlib import Path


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


def save_json(data: dict, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def props_to_map(data: dict) -> dict:
    return {p["property"]: p for p in data.get("properties", []) if "property" in p}


def count_non_null_fields(prop: dict) -> int:
    count = 0
    for k, v in prop.items():
        if k == "property":
            continue
        if isinstance(v, dict):
            for vv in v.values():
                if vv is not None:
                    count += 1
        elif isinstance(v, list):
            flat = []
            for item in v:
                if isinstance(item, list):
                    flat.extend(item)
                else:
                    flat.append(item)
            if any(x is not None for x in flat):
                count += 1
        elif v is not None:
            count += 1
    return count


def merge_predictions(files: list[Path]) -> dict:

    merged_material = None
    merged_material_type = None
    best_props = {}
    chosen_from = {}

    for fp in files:

        try:
            data = load_json_like(fp)
        except Exception:
            continue

        if merged_material is None:
            merged_material = data.get("material")

        if merged_material_type is None:
            merged_material_type = data.get("material_type")

        for prop in data.get("properties", []):

            prop_name = prop.get("property")
            if not prop_name:
                continue

            score = count_non_null_fields(prop)

            if prop_name not in best_props:
                best_props[prop_name] = prop
                chosen_from[prop_name] = fp.name

            else:

                old_score = count_non_null_fields(best_props[prop_name])

                if score > old_score:
                    best_props[prop_name] = prop
                    chosen_from[prop_name] = fp.name

    return {
        "material": merged_material,
        "material_type": merged_material_type,
        "extraction_metadata": {
            "paper_processed": "merged_from_paper_level_outputs",
            "extraction_model": "merged"
        },
        "properties": list(best_props.values()),
        "_merged_sources": chosen_from
    }


def is_effectively_empty(value):

    if value is None:
        return True

    if isinstance(value, dict):
        return all(is_effectively_empty(v) for v in value.values())

    if isinstance(value, list):

        flat = []

        for item in value:
            if isinstance(item, list):
                flat.extend(item)
            else:
                flat.append(item)

        return all(is_effectively_empty(v) for v in flat)

    return False


def compare_values(gt_val, pred_val):

    if gt_val is None:
        return True

    return not is_effectively_empty(pred_val)


def compare_property_fields(gt_prop: dict, pred_prop: dict):

    incomplete = {}

    for key, gt_val in gt_prop.items():

        if key == "property":
            continue

        if key not in pred_prop:
            incomplete[key] = {"reason": "missing_key"}
            continue

        pred_val = pred_prop[key]

        # ignore detailed metadata inside source
        if key == "source":
            if not isinstance(pred_val, dict):
                incomplete[key] = {"reason": "missing_source"}
            continue

        if isinstance(gt_val, dict):

            sub_missing = {}

            for subk, sub_gt_val in gt_val.items():

                if subk not in pred_val:
                    sub_missing[subk] = "missing_key"

                elif not compare_values(sub_gt_val, pred_val[subk]):
                    sub_missing[subk] = "null_or_empty"

            if sub_missing:
                incomplete[key] = sub_missing

        elif isinstance(gt_val, list):

            if not compare_values(gt_val, pred_val):
                incomplete[key] = {"reason": "null_or_empty"}

        else:

            if not compare_values(gt_val, pred_val):
                incomplete[key] = {"reason": "null_or_empty"}

    return incomplete


def compare(gt: dict, pred: dict):

    report = {
        "material_match": gt.get("material") == pred.get("material"),
        "material_type_match": gt.get("material_type") == pred.get("material_type"),
        "missing_properties": [],
        "extra_properties": [],
        "incomplete_properties": {},
        "complete_properties": [],
        "ground_truth_property_count": 0,
        "prediction_property_count": 0,
        "complete_property_count": 0,
        "property_coverage": 0.0
    }

    gt_map = props_to_map(gt)
    pred_map = props_to_map(pred)

    report["ground_truth_property_count"] = len(gt_map)
    report["prediction_property_count"] = len(pred_map)

    for prop_name, gt_prop in gt_map.items():

        if prop_name not in pred_map:
            report["missing_properties"].append(prop_name)
            continue

        pred_prop = pred_map[prop_name]

        field_report = compare_property_fields(gt_prop, pred_prop)

        if field_report:
            report["incomplete_properties"][prop_name] = field_report
        else:
            report["complete_properties"].append(prop_name)

    for prop_name in pred_map.keys():
        if prop_name not in gt_map:
            report["extra_properties"].append(prop_name)

    report["complete_property_count"] = len(report["complete_properties"])

    if gt_map:
        report["property_coverage"] = round(
            len(report["complete_properties"]) / len(gt_map), 3
        )

    if "_merged_sources" in pred:
        report["merged_sources"] = pred["_merged_sources"]

    return report


def run_validation(gt_path: Path, pred_dir: Path, merged_out: Path, report_out: Path):

    gt = load_json_like(gt_path)

    files = sorted(pred_dir.glob("*.json"))

    merged = merge_predictions(files)

    save_json(merged, merged_out)

    report = compare(gt, merged)

    save_json(report, report_out)

    print(json.dumps(report, indent=2))


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument("--ground-truth", required=True)
    parser.add_argument("--predictions-dir", required=True)
    parser.add_argument("--merged-output", required=True)
    parser.add_argument("--report-output", required=True)

    args = parser.parse_args()

    run_validation(
        Path(args.ground_truth),
        Path(args.predictions_dir),
        Path(args.merged_output),
        Path(args.report_output)
    )


if __name__ == "__main__":
    main()