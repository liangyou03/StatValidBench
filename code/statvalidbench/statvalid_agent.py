from __future__ import annotations
from dataclasses import asdict, dataclass, field
from enum import Enum
import math
from typing import Any, Mapping, Protocol, Sequence

class AgentStage(str, Enum):
    FRAME = 'frame'
    DESIGN = 'design'
    PLAN = 'plan'
    EXECUTE = 'execute'
    REPAIR = 'repair'
    EVIDENCE = 'evidence'
    CANDIDATE = 'candidate'
    VERIFY = 'verify'
    FINAL = 'final'
CORE_INSTRUCTIONS = '\nYou are StatValidAgent, a statistical data-analysis agent. Work only from the\nsupplied task packet and observations returned by the local analysis tool. Do\nnot use or request an answer key, reference answer, evaluator judgment, or\nexternal information.\n\nMaintain an explicit chain from the scientific question and study design to the\nanalysis plan, executed numerical evidence, scientific claim, and selected\nanswer option. Apply only design checks that are relevant to the task. Never\ninvent a result, silently change the estimand, or choose a method because it\nproduces a preferred answer. Return only the structured object requested for\nthe current stage.\n'.strip()
STAGE_INSTRUCTIONS = {AgentStage.FRAME: '\nReconstruct the statistical question. Return analysis_unit, estimand,\noutcome_type, target_population, and decision_target. Each field must be a\nspecific non-empty string grounded in the task packet.\n'.strip(), AgentStage.DESIGN: '\nAudit the study design before choosing a method. Return checks, a list of\nobjects with check_id, feature, relevant, and requirement. Consider dependence\nor grouping, multiple outcomes or comparisons, exposure or time at risk,\ncovariate adjustment, target-population weighting, validation leakage, timing,\nand selection versus confirmation. Mark a check relevant only when it can\nchange the estimate, uncertainty, validation target, or interpretation.\n'.strip(), AgentStage.PLAN: '\nConstruct a small executable analysis graph. Return steps, a list of objects\nwith step_id, purpose, code, expected_output, depends_on, and addresses.\nDependencies must refer to earlier or otherwise resolvable step IDs. Each\nrelevant design check must be covered by at least one addresses entry. Code\nmust read only the supplied local data and print decision-relevant values.\n'.strip(), AgentStage.REPAIR: '\nRepair the failed analysis step without changing its scientific purpose or the\ntarget estimand. Return step_id, replacement code, and a concise reason. Use the\nerror observation to correct the implementation rather than replacing the\nanalysis with a method that is easier to run.\n'.strip(), AgentStage.EVIDENCE: '\nExtract the minimum numerical evidence required for the decision. Return items,\na list of objects with name, value, and source_step. Every value must be copied\nor computed from a successful execution observation, and source_step must name\nthe step that produced it. Include at least one finite numeric value.\n'.strip(), AgentStage.CANDIDATE: '\nMap the executed evidence to one listed answer option. Return answer_id, one\nconcise scientific claim, and a rationale that explains the mapping. Preserve\nthe estimand, population, direction, comparison, and uncertainty established by\nthe analysis. Do not overstate association as causation or non-significance as\nproof of no effect.\n'.strip(), AgentStage.VERIFY: '\nAudit whether the proposed answer is supported. Return checks containing four\nbooleans named design_to_plan, plan_to_evidence, evidence_to_claim, and\nclaim_to_answer; return a list of concrete issues; and set next_action to\naccept, revise_answer, revise_analysis, or not_evaluable. Accept only if every\nlink is supported and there are no unresolved issues. This audit may use only\nthe task packet and executed artifacts, never an answer key.\n'.strip()}

class AgentProtocolError(ValueError):
    pass

class AgentBackend(Protocol):

    def respond(self, *, stage: AgentStage, instructions: str, context: Mapping[str, Any]) -> Mapping[str, Any]:
        ...

class AnalysisExecutor(Protocol):

    def execute(self, *, step_id: str, code: str) -> 'ExecutionResult':
        ...

@dataclass(frozen=True)
class TaskPacket:
    task_id: str
    question: str
    context: str
    data_file: str
    variables: Mapping[str, str]
    answer_options: Mapping[str, str]

    def __post_init__(self) -> None:
        for name in ('task_id', 'question', 'context', 'data_file'):
            _nonempty_string(getattr(self, name), name)
        if not self.variables:
            raise AgentProtocolError('Task packet requires variable definitions.')
        if len(self.answer_options) < 2:
            raise AgentProtocolError('Task packet requires at least two answer options.')
        for (key, value) in self.variables.items():
            _nonempty_string(key, 'variable name')
            _nonempty_string(value, f'definition for {key}')
        for (key, value) in self.answer_options.items():
            _nonempty_string(key, 'answer option ID')
            _nonempty_string(value, f'meaning for {key}')

    @classmethod
    def from_mapping(cls, payload: Mapping[str, Any]) -> 'TaskPacket':
        return cls(task_id=payload['task_id'], question=payload['question'], context=payload['context'], data_file=payload['data_file'], variables=payload['variables'], answer_options=payload['answer_options'])

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)

@dataclass(frozen=True)
class StatValidPolicy:
    max_execution_repairs: int = 1
    max_support_revisions: int = 1
    max_analysis_revisions: int = 1

    def __post_init__(self) -> None:
        for name in ('max_execution_repairs', 'max_support_revisions', 'max_analysis_revisions'):
            if getattr(self, name) < 0:
                raise AgentProtocolError(f'{name} must be non-negative.')

@dataclass(frozen=True)
class AnalysisFrame:
    analysis_unit: str
    estimand: str
    outcome_type: str
    target_population: str
    decision_target: str

@dataclass(frozen=True)
class DesignCheck:
    check_id: str
    feature: str
    relevant: bool
    requirement: str

@dataclass(frozen=True)
class PlanStep:
    step_id: str
    purpose: str
    code: str
    expected_output: str
    depends_on: tuple[str, ...]
    addresses: tuple[str, ...]

@dataclass(frozen=True)
class ExecutionResult:
    step_id: str
    code: str
    stdout: str
    stderr: str
    exit_code: int

    @property
    def succeeded(self) -> bool:
        return self.exit_code == 0

@dataclass(frozen=True)
class EvidenceItem:
    name: str
    value: Any
    source_step: str

@dataclass(frozen=True)
class AnswerCandidate:
    answer_id: str
    claim: str
    rationale: str

@dataclass(frozen=True)
class SupportAudit:
    checks: Mapping[str, bool]
    issues: tuple[str, ...]
    next_action: str

    @property
    def accepted(self) -> bool:
        return self.next_action == 'accept' and all(self.checks.values()) and (not self.issues)

@dataclass(frozen=True)
class AgentEvent:
    sequence: int
    stage: AgentStage
    summary: str

@dataclass(frozen=True)
class StatValidRun:
    task_id: str
    accepted: bool
    final_record: Mapping[str, Any]
    frame: AnalysisFrame | None = None
    design_checks: tuple[DesignCheck, ...] = ()
    plan: tuple[PlanStep, ...] = ()
    observations: tuple[ExecutionResult, ...] = ()
    evidence: tuple[EvidenceItem, ...] = ()
    support_audits: tuple[SupportAudit, ...] = ()
    events: tuple[AgentEvent, ...] = ()

    def as_dict(self) -> dict[str, Any]:
        return {'task_id': self.task_id, 'accepted': self.accepted, 'final_record': dict(self.final_record), 'frame': asdict(self.frame) if self.frame else None, 'design_checks': [asdict(item) for item in self.design_checks], 'plan': [asdict(item) for item in self.plan], 'observations': [asdict(item) for item in self.observations], 'evidence': [asdict(item) for item in self.evidence], 'support_audits': [asdict(item) for item in self.support_audits], 'events': [{'sequence': item.sequence, 'stage': item.stage.value, 'summary': item.summary} for item in self.events]}

@dataclass
class _RunState:
    frame: AnalysisFrame | None = None
    design_checks: tuple[DesignCheck, ...] = ()
    plan: tuple[PlanStep, ...] = ()
    observations: list[ExecutionResult] = field(default_factory=list)
    evidence: tuple[EvidenceItem, ...] = ()
    candidate: AnswerCandidate | None = None
    audits: list[SupportAudit] = field(default_factory=list)
    events: list[AgentEvent] = field(default_factory=list)

    def record(self, stage: AgentStage, summary: str) -> None:
        self.events.append(AgentEvent(len(self.events) + 1, stage, summary))

class StatValidAgent:

    def __init__(self, backend: AgentBackend, executor: AnalysisExecutor, policy: StatValidPolicy | None=None):
        self.backend = backend
        self.executor = executor
        self.policy = policy or StatValidPolicy()

    def run(self, task: TaskPacket | Mapping[str, Any]) -> StatValidRun:
        packet = task if isinstance(task, TaskPacket) else TaskPacket.from_mapping(task)
        state = _RunState()
        try:
            state.frame = self._build_frame(packet)
            state.record(AgentStage.FRAME, 'Statistical target reconstructed.')
            state.design_checks = self._audit_design(packet, state.frame)
            relevant_count = sum((item.relevant for item in state.design_checks))
            state.record(AgentStage.DESIGN, f'Design audit retained {relevant_count} relevant checks.')
            analysis_revision = 0
            revision_context: Mapping[str, Any] | None = None
            while True:
                state.plan = self._build_plan(packet, state.frame, state.design_checks, revision_context)
                state.record(AgentStage.PLAN, f'Analysis graph contains {len(state.plan)} executable steps.')
                round_observations = self._execute_plan(packet, state, state.plan)
                state.observations.extend(round_observations)
                state.record(AgentStage.EXECUTE, f'Executed {len(round_observations)} analysis actions.')
                state.evidence = self._extract_evidence(packet, state.frame, state.design_checks, state.plan, round_observations)
                state.record(AgentStage.EVIDENCE, f'Linked {len(state.evidence)} evidence items to successful actions.')
                state.candidate = self._form_candidate(packet, state.frame, state.evidence, previous=None, audit=None)
                state.record(AgentStage.CANDIDATE, 'Candidate claim and answer formed.')
                support_revision = 0
                while True:
                    audit = self._verify_support(packet, state)
                    state.audits.append(audit)
                    state.record(AgentStage.VERIFY, f'Support audit requested {audit.next_action}.')
                    if audit.next_action == 'accept':
                        self._enforce_support_gate(packet, state, audit)
                        result = self._completed_record(state)
                        state.record(AgentStage.FINAL, 'Supported final record emitted.')
                        return self._finish(packet, state, True, result)
                    if audit.next_action == 'revise_answer' and support_revision < self.policy.max_support_revisions:
                        support_revision += 1
                        previous = state.candidate
                        state.candidate = self._form_candidate(packet, state.frame, state.evidence, previous=previous, audit=audit)
                        state.record(AgentStage.CANDIDATE, f'Candidate revised after support audit {support_revision}.')
                        continue
                    if audit.next_action == 'revise_analysis' and analysis_revision < self.policy.max_analysis_revisions:
                        analysis_revision += 1
                        revision_context = {'previous_plan': [asdict(item) for item in state.plan], 'support_issues': list(audit.issues), 'revision_round': analysis_revision}
                        break
                    reason = '; '.join(audit.issues) or f'Support audit could not resolve action {audit.next_action}.'
                    raise AgentProtocolError(reason)
        except (AgentProtocolError, KeyError, TypeError) as error:
            state.record(AgentStage.FINAL, 'No supported final record could be emitted.')
            return self._finish(packet, state, False, self._failure_record(str(error)))

    def _respond(self, stage: AgentStage, context: Mapping[str, Any]) -> Mapping[str, Any]:
        response = self.backend.respond(stage=stage, instructions=f'{CORE_INSTRUCTIONS}\n\n{STAGE_INSTRUCTIONS[stage]}', context=context)
        if not isinstance(response, Mapping):
            raise AgentProtocolError(f'{stage.value} stage must return an object.')
        return response

    def _build_frame(self, task: TaskPacket) -> AnalysisFrame:
        response = self._respond(AgentStage.FRAME, {'task': task.as_dict()})
        return AnalysisFrame(analysis_unit=_field_string(response, 'analysis_unit'), estimand=_field_string(response, 'estimand'), outcome_type=_field_string(response, 'outcome_type'), target_population=_field_string(response, 'target_population'), decision_target=_field_string(response, 'decision_target'))

    def _audit_design(self, task: TaskPacket, frame: AnalysisFrame) -> tuple[DesignCheck, ...]:
        response = self._respond(AgentStage.DESIGN, {'task': task.as_dict(), 'analysis_frame': asdict(frame)})
        raw_checks = _object_list(response, 'checks')
        checks = tuple((DesignCheck(check_id=_field_string(item, 'check_id'), feature=_field_string(item, 'feature'), relevant=_field_bool(item, 'relevant'), requirement=_field_string(item, 'requirement')) for item in raw_checks))
        identifiers = [item.check_id for item in checks]
        if len(identifiers) != len(set(identifiers)):
            raise AgentProtocolError('Design-check IDs must be unique.')
        return checks

    def _build_plan(self, task: TaskPacket, frame: AnalysisFrame, checks: tuple[DesignCheck, ...], revision: Mapping[str, Any] | None) -> tuple[PlanStep, ...]:
        context: dict[str, Any] = {'task': task.as_dict(), 'analysis_frame': asdict(frame), 'design_checks': [asdict(item) for item in checks]}
        if revision:
            context['revision'] = dict(revision)
        response = self._respond(AgentStage.PLAN, context)
        raw_steps = _object_list(response, 'steps')
        steps = tuple((PlanStep(step_id=_field_string(item, 'step_id'), purpose=_field_string(item, 'purpose'), code=_field_string(item, 'code'), expected_output=_field_string(item, 'expected_output'), depends_on=_string_tuple(item, 'depends_on'), addresses=_string_tuple(item, 'addresses')) for item in raw_steps))
        if not steps:
            raise AgentProtocolError('Analysis plan requires at least one step.')
        ordered = _topological_steps(steps)
        relevant = {item.check_id for item in checks if item.relevant}
        addressed = {check_id for step in ordered for check_id in step.addresses}
        unknown = addressed - {item.check_id for item in checks}
        if unknown:
            raise AgentProtocolError('Plan addresses unknown design checks: ' + ', '.join(sorted(unknown)))
        missing = relevant - addressed
        if missing:
            raise AgentProtocolError('Plan does not address relevant design checks: ' + ', '.join(sorted(missing)))
        return ordered

    def _execute_plan(self, task: TaskPacket, state: _RunState, plan: tuple[PlanStep, ...]) -> tuple[ExecutionResult, ...]:
        observations: list[ExecutionResult] = []
        successful_steps: set[str] = set()
        for step in plan:
            unmet = set(step.depends_on) - successful_steps
            if unmet:
                raise AgentProtocolError(f'Step {step.step_id} has unsuccessful dependencies: ' + ', '.join(sorted(unmet)))
            observation = self._execute(step.step_id, step.code)
            observations.append(observation)
            repairs = 0
            while not observation.succeeded and repairs < self.policy.max_execution_repairs:
                repairs += 1
                response = self._respond(AgentStage.REPAIR, {'task': task.as_dict(), 'analysis_frame': asdict(state.frame), 'step': asdict(step), 'failed_observation': asdict(observation), 'repair_number': repairs})
                if _field_string(response, 'step_id') != step.step_id:
                    raise AgentProtocolError('Repair must preserve the failed step ID.')
                replacement = _field_string(response, 'code')
                _field_string(response, 'reason')
                state.record(AgentStage.REPAIR, f'Repaired failed step {step.step_id}.')
                observation = self._execute(step.step_id, replacement)
                observations.append(observation)
            if not observation.succeeded:
                raise AgentProtocolError(f"Analysis step {step.step_id} failed after {repairs} repairs: {observation.stderr.strip() or 'unknown execution error'}")
            successful_steps.add(step.step_id)
        return tuple(observations)

    def _execute(self, step_id: str, code: str) -> ExecutionResult:
        result = self.executor.execute(step_id=step_id, code=code)
        if not isinstance(result, ExecutionResult):
            raise AgentProtocolError('Executor must return ExecutionResult.')
        if result.step_id != step_id:
            raise AgentProtocolError('Executor returned an observation for the wrong step.')
        return result

    def _extract_evidence(self, task: TaskPacket, frame: AnalysisFrame, checks: tuple[DesignCheck, ...], plan: tuple[PlanStep, ...], observations: tuple[ExecutionResult, ...]) -> tuple[EvidenceItem, ...]:
        response = self._respond(AgentStage.EVIDENCE, {'task': task.as_dict(), 'analysis_frame': asdict(frame), 'design_checks': [asdict(item) for item in checks], 'plan': [asdict(item) for item in plan], 'observations': [asdict(item) for item in observations]})
        raw_items = _object_list(response, 'items')
        items = tuple((EvidenceItem(name=_field_string(item, 'name'), value=item.get('value'), source_step=_field_string(item, 'source_step')) for item in raw_items))
        if not items:
            raise AgentProtocolError('Evidence ledger requires at least one item.')
        successful = {item.step_id for item in observations if item.succeeded}
        for item in items:
            if item.source_step not in successful:
                raise AgentProtocolError(f'Evidence item {item.name!r} must cite a successful executed step.')
        if not any((_contains_finite_number(item.value) for item in items)):
            raise AgentProtocolError('Evidence ledger requires a finite numeric value.')
        return items

    def _form_candidate(self, task: TaskPacket, frame: AnalysisFrame, evidence: tuple[EvidenceItem, ...], *, previous: AnswerCandidate | None, audit: SupportAudit | None) -> AnswerCandidate:
        context: dict[str, Any] = {'task': task.as_dict(), 'analysis_frame': asdict(frame), 'evidence': [asdict(item) for item in evidence]}
        if previous and audit:
            context['previous_candidate'] = asdict(previous)
            context['support_issues'] = list(audit.issues)
        response = self._respond(AgentStage.CANDIDATE, context)
        candidate = AnswerCandidate(answer_id=_field_string(response, 'answer_id'), claim=_field_string(response, 'claim'), rationale=_field_string(response, 'rationale'))
        if candidate.answer_id not in task.answer_options:
            raise AgentProtocolError(f'Candidate answer {candidate.answer_id!r} is not a listed option.')
        return candidate

    def _verify_support(self, task: TaskPacket, state: _RunState) -> SupportAudit:
        response = self._respond(AgentStage.VERIFY, {'task': task.as_dict(), 'analysis_frame': asdict(state.frame), 'design_checks': [asdict(item) for item in state.design_checks], 'plan': [asdict(item) for item in state.plan], 'observations': [asdict(item) for item in state.observations], 'evidence': [asdict(item) for item in state.evidence], 'candidate': asdict(state.candidate)})
        raw_checks = response.get('checks')
        if not isinstance(raw_checks, Mapping):
            raise AgentProtocolError('Support audit requires a checks object.')
        required = {'design_to_plan', 'plan_to_evidence', 'evidence_to_claim', 'claim_to_answer'}
        if set(raw_checks) != required:
            raise AgentProtocolError('Support audit must return exactly four named checks.')
        checks = {name: _field_bool(raw_checks, name) for name in sorted(required)}
        raw_issues = response.get('issues')
        if not isinstance(raw_issues, list) or not all((isinstance(item, str) and item.strip() for item in raw_issues)):
            raise AgentProtocolError('Support-audit issues must be a list of strings.')
        next_action = _field_string(response, 'next_action')
        if next_action not in {'accept', 'revise_answer', 'revise_analysis', 'not_evaluable'}:
            raise AgentProtocolError(f'Unsupported support-audit action: {next_action}')
        return SupportAudit(checks, tuple((item.strip() for item in raw_issues)), next_action)

    def _enforce_support_gate(self, task: TaskPacket, state: _RunState, audit: SupportAudit) -> None:
        if state.frame is None or state.candidate is None:
            raise AgentProtocolError('Support gate is missing required analysis artifacts.')
        if state.candidate.answer_id not in task.answer_options:
            raise AgentProtocolError('Support gate rejected an unknown answer option.')
        if not state.plan or not state.evidence:
            raise AgentProtocolError('Support gate requires an executed plan and evidence.')
        if not audit.accepted:
            raise AgentProtocolError('Support gate rejected unresolved consistency checks.')

    def _completed_record(self, state: _RunState) -> dict[str, Any]:
        frame = state.frame
        candidate = state.candidate
        if frame is None or candidate is None:
            raise AgentProtocolError('Completed record is missing required artifacts.')
        procedure = '; '.join((step.purpose for step in state.plan))
        relevant_checks = [f'{item.check_id}: {item.requirement}' for item in state.design_checks if item.relevant]
        return {'analysis_status': 'completed', 'answer_id': candidate.answer_id, 'claim': candidate.claim, 'analysis_plan': {'analysis_unit': frame.analysis_unit, 'estimand': frame.estimand, 'procedure': procedure, 'design_checks': relevant_checks}, 'evidence': [{'name': item.name, 'value': item.value} for item in state.evidence], 'failure_reason': None}

    @staticmethod
    def _failure_record(reason: str) -> dict[str, Any]:
        return {'analysis_status': 'not_evaluable', 'answer_id': None, 'claim': None, 'analysis_plan': None, 'evidence': None, 'failure_reason': reason or 'The support chain could not be completed.'}

    @staticmethod
    def _finish(task: TaskPacket, state: _RunState, accepted: bool, record: Mapping[str, Any]) -> StatValidRun:
        return StatValidRun(task_id=task.task_id, accepted=accepted, final_record=dict(record), frame=state.frame, design_checks=state.design_checks, plan=state.plan, observations=tuple(state.observations), evidence=state.evidence, support_audits=tuple(state.audits), events=tuple(state.events))

def _nonempty_string(value: Any, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise AgentProtocolError(f'{name} must be a non-empty string.')
    return value.strip()

def _field_string(payload: Mapping[str, Any], name: str) -> str:
    return _nonempty_string(payload.get(name), name)

def _field_bool(payload: Mapping[str, Any], name: str) -> bool:
    value = payload.get(name)
    if not isinstance(value, bool):
        raise AgentProtocolError(f'{name} must be boolean.')
    return value

def _object_list(payload: Mapping[str, Any], name: str) -> list[Mapping[str, Any]]:
    value = payload.get(name)
    if not isinstance(value, list) or not all((isinstance(item, Mapping) for item in value)):
        raise AgentProtocolError(f'{name} must be a list of objects.')
    return value

def _string_tuple(payload: Mapping[str, Any], name: str) -> tuple[str, ...]:
    value = payload.get(name)
    if not isinstance(value, list) or not all((isinstance(item, str) and item.strip() for item in value)):
        raise AgentProtocolError(f'{name} must be a list of strings.')
    return tuple((item.strip() for item in value))

def _contains_finite_number(value: Any) -> bool:
    if isinstance(value, bool):
        return False
    if isinstance(value, (int, float)):
        return math.isfinite(float(value))
    if isinstance(value, Sequence) and (not isinstance(value, (str, bytes))):
        return bool(value) and all((_contains_finite_number(item) for item in value))
    return False

def _topological_steps(steps: tuple[PlanStep, ...]) -> tuple[PlanStep, ...]:
    by_id = {step.step_id: step for step in steps}
    if len(by_id) != len(steps):
        raise AgentProtocolError('Analysis-step IDs must be unique.')
    for step in steps:
        unknown = set(step.depends_on) - set(by_id)
        if unknown:
            raise AgentProtocolError(f'Step {step.step_id} has unknown dependencies: ' + ', '.join(sorted(unknown)))
        if step.step_id in step.depends_on:
            raise AgentProtocolError(f'Step {step.step_id} cannot depend on itself.')
    remaining = {step.step_id: set(step.depends_on) for step in steps}
    ordered: list[PlanStep] = []
    while remaining:
        ready = [step_id for (step_id, dependencies) in remaining.items() if not dependencies]
        if not ready:
            raise AgentProtocolError('Analysis plan contains a dependency cycle.')
        for step_id in ready:
            ordered.append(by_id[step_id])
            del remaining[step_id]
        for dependencies in remaining.values():
            dependencies.difference_update(ready)
    return tuple(ordered)
