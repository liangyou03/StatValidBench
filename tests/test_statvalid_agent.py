from collections import defaultdict, deque

from statvalidbench.statvalid_agent import (
    AgentStage,
    ExecutionResult,
    StatValidAgent,
    StatValidPolicy,
    TaskPacket,
)


class ScriptedBackend:
    def __init__(self, responses):
        self.responses = {
            stage: deque(items) for stage, items in responses.items()
        }
        self.calls = []

    def respond(self, *, stage, instructions, context):
        self.calls.append((stage, instructions, context))
        return self.responses[stage].popleft()


class ScriptedExecutor:
    def __init__(self, failures=()):
        self.failures = set(failures)
        self.calls = defaultdict(int)

    def execute(self, *, step_id, code):
        self.calls[step_id] += 1
        if (step_id, self.calls[step_id]) in self.failures:
            return ExecutionResult(
                step_id=step_id,
                code=code,
                stdout="",
                stderr="temporary analysis error",
                exit_code=1,
            )
        return ExecutionResult(
            step_id=step_id,
            code=code,
            stdout="mean_difference=2.0\np_value=0.01",
            stderr="",
            exit_code=0,
        )


def _task():
    return TaskPacket(
        task_id="study_001",
        question="What association is supported?",
        context="Each row represents one independently sampled participant.",
        data_file="data.csv",
        variables={
            "exposure": "binary exposure",
            "outcome": "continuous outcome",
        },
        answer_options={
            "positive": "positive association",
            "negative": "negative association",
            "none": "no supported association",
        },
    )


def _responses():
    return {
        AgentStage.FRAME: [
            {
                "analysis_unit": "participant",
                "estimand": "mean outcome difference",
                "outcome_type": "continuous",
                "target_population": "sampled participants",
                "decision_target": "direction of the adjusted difference",
            }
        ],
        AgentStage.DESIGN: [
            {
                "checks": [
                    {
                        "check_id": "independence",
                        "feature": "one row per participant",
                        "relevant": True,
                        "requirement": "analyze participants as independent units",
                    },
                    {
                        "check_id": "multiplicity",
                        "feature": "one target outcome",
                        "relevant": False,
                        "requirement": "none",
                    },
                ]
            }
        ],
        AgentStage.PLAN: [
            {
                "steps": [
                    {
                        "step_id": "estimate",
                        "purpose": "estimate and test the mean difference",
                        "code": "print('mean_difference=2.0\\np_value=0.01')",
                        "expected_output": "mean difference and p value",
                        "depends_on": [],
                        "addresses": ["independence"],
                    }
                ]
            }
        ],
        AgentStage.EVIDENCE: [
            {
                "items": [
                    {
                        "name": "mean difference",
                        "value": 2.0,
                        "source_step": "estimate",
                    },
                    {
                        "name": "p value",
                        "value": 0.01,
                        "source_step": "estimate",
                    },
                ]
            }
        ],
        AgentStage.CANDIDATE: [
            {
                "answer_id": "positive",
                "claim": "Exposure is positively associated with outcome.",
                "rationale": "The estimated difference is positive and the p value is below 0.05.",
            }
        ],
        AgentStage.VERIFY: [
            {
                "checks": {
                    "design_to_plan": True,
                    "plan_to_evidence": True,
                    "evidence_to_claim": True,
                    "claim_to_answer": True,
                },
                "issues": [],
                "next_action": "accept",
            }
        ],
    }


def test_statvalid_agent_runs_auditable_analysis_graph():
    backend = ScriptedBackend(_responses())
    executor = ScriptedExecutor()

    run = StatValidAgent(backend, executor).run(_task())

    assert run.final_record["analysis_status"] == "completed"
    assert run.final_record["answer_id"] == "positive"
    assert run.final_record["evidence"] == [
        {"name": "mean difference", "value": 2.0},
        {"name": "p value", "value": 0.01},
    ]
    assert run.accepted is True
    assert [event.stage for event in run.events] == [
        AgentStage.FRAME,
        AgentStage.DESIGN,
        AgentStage.PLAN,
        AgentStage.EXECUTE,
        AgentStage.EVIDENCE,
        AgentStage.CANDIDATE,
        AgentStage.VERIFY,
        AgentStage.FINAL,
    ]


def test_statvalid_agent_repairs_failed_execution_before_using_evidence():
    responses = _responses()
    responses[AgentStage.REPAIR] = [
        {
            "step_id": "estimate",
            "code": "print('mean_difference=2.0\\np_value=0.01')",
            "reason": "replace the failed calculation",
        }
    ]
    backend = ScriptedBackend(responses)
    executor = ScriptedExecutor(failures={("estimate", 1)})

    run = StatValidAgent(
        backend,
        executor,
        StatValidPolicy(max_execution_repairs=1),
    ).run(_task())

    assert run.accepted is True
    assert [observation.exit_code for observation in run.observations] == [1, 0]
    assert AgentStage.REPAIR in [event.stage for event in run.events]


def test_statvalid_agent_rejects_evidence_without_execution_provenance():
    responses = _responses()
    responses[AgentStage.EVIDENCE] = [
        {
            "items": [
                {
                    "name": "mean difference",
                    "value": 2.0,
                    "source_step": "unexecuted_step",
                }
            ]
        }
    ]
    backend = ScriptedBackend(responses)

    run = StatValidAgent(backend, ScriptedExecutor()).run(_task())

    assert run.accepted is False
    assert run.final_record["analysis_status"] == "not_evaluable"
    assert "successful executed step" in run.final_record["failure_reason"]


def test_statvalid_agent_revises_an_inconsistent_answer_then_rechecks_it():
    responses = _responses()
    responses[AgentStage.VERIFY] = [
        {
            "checks": {
                "design_to_plan": True,
                "plan_to_evidence": True,
                "evidence_to_claim": True,
                "claim_to_answer": False,
            },
            "issues": ["The answer option conflicts with the positive claim."],
            "next_action": "revise_answer",
        },
        {
            "checks": {
                "design_to_plan": True,
                "plan_to_evidence": True,
                "evidence_to_claim": True,
                "claim_to_answer": True,
            },
            "issues": [],
            "next_action": "accept",
        },
    ]
    responses[AgentStage.CANDIDATE] = [
        {
            "answer_id": "negative",
            "claim": "Exposure is positively associated with outcome.",
            "rationale": "Initial mapping error.",
        },
        {
            "answer_id": "positive",
            "claim": "Exposure is positively associated with outcome.",
            "rationale": "The positive estimate maps to the positive option.",
        },
    ]
    backend = ScriptedBackend(responses)

    run = StatValidAgent(
        backend,
        ScriptedExecutor(),
        StatValidPolicy(max_support_revisions=1),
    ).run(_task())

    assert run.accepted is True
    assert run.final_record["answer_id"] == "positive"
    assert [stage for stage, _, _ in backend.calls].count(AgentStage.CANDIDATE) == 2
    assert [stage for stage, _, _ in backend.calls].count(AgentStage.VERIFY) == 2
