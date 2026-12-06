StatValidBench Core Prompt Templates
====================================

Purpose
-------
These files document the model-visible core prompt design for the paired
Generic Agent and StatValidAgent comparison. Placeholder fields are used in
place of task-specific content.

Included
--------
- The core Generic Agent instruction.
- The core StatValidAgent instruction, including its five-step workflow.
- A detailed scientific specification of the StatValidAgent protocol.
- The task-packet message template shared by both agents.
- The final output-record schema shared by both agents.

Not included
------------
- Credentials, API settings, endpoints, provider or model routing, and runtime
  resource settings.
- Task data, fixed answer keys, reference analyses, or hidden evaluator inputs.
- Model responses, scores, aggregate counts, figures, or any experimental
  results.

Files
-----
- generic_agent_core_prompt.txt
- statvalid_agent_core_prompt.txt
- statvalid_agent_protocol_specification.txt
- task_packet_template.txt
- output_record_schema.example.json
- output_record_schema.not_evaluable.example.json

The core prompt records the model-visible intervention used in the comparison.
The protocol specification explains that intervention in greater detail; it is
not an additional prompt and was not supplied to the model. Neither document
includes the software wrapper used to send requests or manage execution.
