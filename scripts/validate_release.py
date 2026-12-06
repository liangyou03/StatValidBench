"""Check archive provenance and completeness without calling a provider."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def main():
    manifest = json.loads((ROOT / "docs/supplement_manifest.json").read_text())
    for name, digest in manifest["files"].items():
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Supplement file changed: {name}")
    tasks = {p.parent.name for p in (ROOT / "data/tasks").glob("*/task.json")}
    keys = {p.stem for p in (ROOT / "data/answer_keys").glob("*.json")}
    expected = {f"study_{i:03d}" for i in range(1, 93)}
    if tasks != expected or keys != expected:
        raise ValueError("Expected exactly 92 matching tasks and keys")
    counts = {"simulation": 0, "public_data": 0}
    for task_id in sorted(tasks):
        folder = ROOT / "data/tasks" / task_id
        task = json.loads((folder / "task.json").read_text())
        key = json.loads((ROOT / "data/answer_keys" / f"{task_id}.json").read_text())
        if task["task_id"] != task_id:
            raise ValueError(f"Task ID mismatch: {task_id}")
        data = (folder / task["data_file"]).resolve()
        if not data.is_relative_to(folder.resolve()) or not data.is_file():
            raise ValueError(f"Missing or invalid data: {task_id}")
        if not key["accepted_answers"] or not set(key["accepted_answers"]).issubset(task["answer_options"]):
            raise ValueError(f"Invalid answers: {task_id}")
        counts[key["kind"]] += 1
    if counts != {"simulation": 72, "public_data": 20}:
        raise ValueError(counts)
    print(json.dumps({"verified_supplement_files": len(manifest["files"]), **counts}))

if __name__ == "__main__":
    main()
