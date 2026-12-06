# StatValidBench

Benchmark and method implementation accompanying **StatValidBench: Benchmarking Statistical Conclusion Support in Data Analysis Agents**.

The benchmark contains **72 simulation tasks** across six statistical settings and **20 public-data tasks** with expert-confirmed answer keys. It evaluates whether an agent's statistical conclusion is supported by the data and study context.

## Contents

- `data/tasks/`: task descriptions and CSV data.
- `data/answer_keys/`: evaluator-only answer keys.
- `code/statvalidbench/`: reference calculations and StatValidAgent implementation.
- `prompt_templates/`: agent prompts, output schemas, and protocol specification.
- `expert_review_interface/`: local interface for expert review.

Give agents only the task descriptions and data; keep answer keys outside their accessible workspace. To use StatValidAgent with a model, implement its `AgentBackend` and `AnalysisExecutor` interfaces.

This release provides the benchmark and method implementation. Per-task model results and experiment logs are not included. See [data notice](DATA_NOTICE.txt) for data-use terms.
