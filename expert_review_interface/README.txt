StatValidBench Expert Conclusion Review
=======================================

Purpose
-------
This folder contains a small, fully local interface for expert review of a
model's statistical conclusion. It displays the task packet, selected answer,
claim, supporting evidence, and analysis summary, then records whether the
conclusion is Supported, Unsupported, or requires adjudication.

The included records are illustrative examples only. They are not benchmark
tasks and must not be interpreted as completed expert reviews.

Open the interface
------------------
1. Double-click index.html. No installation or local server is required.
2. Review the illustrative records, or choose "Import packet" to load a local
   JSON packet that follows the format in review_items.example.json.
3. Enter a reviewer name or ID, select a decision, and save the record.
4. Use "Export review" for a JSON audit record or "Export CSV" for a table.

Local-only operation
--------------------
- The interface contains no remote dependencies, fonts, analytics, or telemetry.
- A restrictive Content Security Policy blocks network connections.
- JSON import uses the browser's local FileReader API.
- Exports are generated in the browser and downloaded directly to the device.
- Decisions may be cached in browser-local storage for convenience. Always
  export the final review file before closing or moving to another device.

Import format
-------------
The top-level object requires a non-empty "items" array. Each item requires:

- task_id
- question
- model_output.selected_answer
- model_output.claim

Recommended fields are:

- source
- study_context
- answer_choices
- model
- protocol
- model_output.evidence (array of strings)
- model_output.analysis_summary

Every task_id must be unique within a packet. Imported text is escaped before
display, and imported files are never uploaded.

Export format
-------------
The JSON export records the packet identifier, interface version, export time,
reviewer identifier, decision, reason codes, rationale, and review timestamp.
Pending items remain in the export with decision set to "pending".
