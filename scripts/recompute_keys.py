from __future__ import annotations
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'code'))
from statvalidbench.reference import resolve_simulation_answers

def main() -> None:
    task_root = ROOT / 'data' / 'tasks'
    key_root = ROOT / 'data' / 'answer_keys'
    simulation_count = 0
    public_count = 0
    for key_path in sorted(key_root.glob('*.json')):
        task_id = key_path.stem
        task_path = task_root / task_id / 'task.json'
        task = json.loads(task_path.read_text(encoding='utf-8'))
        key = json.loads(key_path.read_text(encoding='utf-8'))
        accepted = set(key['accepted_answers'])
        if not accepted.issubset(task['answer_options']):
            raise ValueError(f'Invalid answer key for {task_id}')
        if key['kind'] == 'simulation':
            observed = resolve_simulation_answers(task_path.parent / task['data_file'], key)
            if observed != accepted:
                raise ValueError(f'Recomputed key mismatch for {task_id}')
            simulation_count += 1
        elif key['kind'] == 'public_data' and key.get('validation') == 'expert_confirmed':
            public_count += 1
        else:
            raise ValueError(f'Unknown key type for {task_id}')
    print(json.dumps({'simulation_keys_recomputed': simulation_count, 'public_keys_checked': public_count}))
if __name__ == '__main__':
    main()
