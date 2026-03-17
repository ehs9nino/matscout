import argparse
import json
import re
from pathlib import Path


def strip_json_comments(text: str) -> str:
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.DOTALL)
    text = re.sub(r"^\s*//.*$", "", text, flags=re.MULTILINE)
    return text


def load_json_like(path: Path) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        raw = f.read()
    raw = strip_json_comments(raw)
    return json.loads(raw)


def props_to_map(data: dict) -> dict:
    return {p["property"]: p for p in data.get("properties", []) if "property" in p}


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


def property_complete(gt_prop: dict, pred_prop: dict) -> bool:
    for key, gt_val in gt_prop.items():
        if key == "property":
            continue

        if key not in pred_prop:
            return False

        pred_val = pred_prop[key]

        if key == "source":
            if not isinstance(pred_val, dict):
                return False
            continue

        if isinstance(gt_val, dict):
            for subk, sub_gt_val in gt_val.items():
                if subk not in pred_val:
                    return False
                if not compare_values(sub_gt_val, pred_val[subk]):
                    return False

        elif isinstance(gt_val, list):
            if not compare_values(gt_val, pred_val):
                return False

        else:
            if not compare_values(gt_val, pred_val):
                return False

    return True


def evaluate_against_ground_truth(gt: dict, pred: dict) -> dict:
    gt_map = props_to_map(gt)
    pred_map = props_to_map(pred)

    complete = []
    incomplete = []
    missing = []
    extra = []

    for prop_name, gt_prop in gt_map.items():
        if prop_name not in pred_map:
            missing.append(prop_name)
        else:
            if property_complete(gt_prop, pred_map[prop_name]):
                complete.append(prop_name)
            else:
                incomplete.append(prop_name)

    for prop_name in pred_map.keys():
        if prop_name not in gt_map:
            extra.append(prop_name)

    total = len(gt_map)
    complete_count = len(complete)
    coverage = round(complete_count / total, 3) if total else 0.0

    return {
        "ground_truth_property_count": total,
        "prediction_property_count": len(pred_map),
        "complete_property_count": complete_count,
        "property_coverage": coverage,
        "complete_properties": complete,
        "incomplete_properties": incomplete,
        "missing_properties": missing,
        "extra_properties": extra,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--ground-truth", required=True)
    parser.add_argument("--extractor-output", required=True)
    parser.add_argument("--repaired-output", required=True)
    parser.add_argument("--report-output", required=True)
    args = parser.parse_args()

    gt = load_json_like(Path(args.ground_truth))
    extractor = load_json_like(Path(args.extractor_output))
    repaired = load_json_like(Path(args.repaired_output))

    extractor_eval = evaluate_against_ground_truth(gt, extractor)
    repaired_eval = evaluate_against_ground_truth(gt, repaired)

    summary = {
        "material": gt.get("material"),
        "extractor": extractor_eval,
        "repaired": repaired_eval,
        "improvement_in_complete_properties": repaired_eval["complete_property_count"] - extractor_eval["complete_property_count"],
        "improvement_in_coverage": round(repaired_eval["property_coverage"] - extractor_eval["property_coverage"], 3),
    }

    out_path = Path(args.report_output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)

    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()