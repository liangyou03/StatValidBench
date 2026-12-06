StatValidBench Code and Data Supplement
=======================================

Contents
--------
- data/tasks: the model-visible task packets and CSV files.
- data/answer_keys: simulation keys and expert-confirmed public-data keys.
- code/statvalidbench/reference.py: simulation answer-key calculations.
- code/statvalidbench/statvalid_agent.py: provider-independent reference
  implementation of the StatValidAgent protocol.
- scripts/recompute_keys.py: simulation-key verification.
- prompt_templates: core prompts, schemas, and the detailed StatValidAgent
  protocol specification.
- expert_review_interface: the fully local review interface.

Use
---
Install the packages listed in requirements.txt in a Python 3.10 or newer
environment. From the extracted archive, run:

python scripts/recompute_keys.py

Public-data keys are expert-confirmed and are checked against the allowed task
answers; they are not defined by one mandatory statistical procedure.

Scope
-----
The archive contains no credentials, provider configuration, network links, or
model responses, scores, aggregate results, source-data workbook, or figure
generation files.

The reported comparison used the compact model-visible instruction in
prompt_templates/statvalid_agent_core_prompt.txt. The standalone Python module
makes the same scientific workflow explicit for inspection and reuse; it is not
presented as the execution path that generated the reported runs.
