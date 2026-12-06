from __future__ import annotations
from pathlib import Path
from typing import Any
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

def _answer(effect: float, p_value: float, alpha: float=0.05) -> set[str]:
    if not np.isfinite(p_value) or p_value >= alpha:
        return {'none'}
    return {'positive' if effect > 0 else 'negative'}

def _bh_adjusted(p_values: np.ndarray) -> np.ndarray:
    order = np.argsort(p_values)
    ranked = p_values[order]
    adjusted = np.minimum.accumulate((ranked * len(p_values) / np.arange(1, len(p_values) + 1))[::-1])[::-1]
    result = np.empty_like(adjusted)
    result[order] = np.clip(adjusted, 0, 1)
    return result

def _two_group_difference(frame: pd.DataFrame, outcome: str) -> tuple[float, float]:
    treated = frame.loc[frame['exposure'] == 1, outcome]
    control = frame.loc[frame['exposure'] == 0, outcome]
    effect = float(treated.mean() - control.mean())
    p_value = float(stats.ttest_ind(treated, control, equal_var=False).pvalue)
    return (effect, p_value)

def _multiple_testing(frame: pd.DataFrame, reference: dict[str, Any]) -> set[str]:
    outcomes = reference['outcomes']
    (effects, p_values) = zip(*(_two_group_difference(frame, outcome) for outcome in outcomes))
    target = outcomes.index(reference['target'])
    adjusted = _bh_adjusted(np.asarray(p_values, dtype=float))
    return _answer(float(effects[target]), float(adjusted[target]))

def _confounding(frame: pd.DataFrame, reference: dict[str, Any]) -> set[str]:
    design = np.column_stack((np.ones(len(frame)), frame['exposure'], frame['baseline']))
    (coefficients, _, _, _) = np.linalg.lstsq(design, frame['outcome'], rcond=None)
    residuals = frame['outcome'].to_numpy() - design @ coefficients
    degrees = len(frame) - design.shape[1]
    variance = float(residuals @ residuals / degrees)
    standard_error = float(np.sqrt(variance * np.linalg.inv(design.T @ design)[1, 1]))
    p_value = float(2 * stats.t.sf(abs(coefficients[1] / standard_error), degrees))
    return _answer(float(coefficients[1]), p_value)

def _group_validation(frame: pd.DataFrame, reference: dict[str, Any]) -> set[str]:
    features = frame[['feature_a', 'feature_b']]
    target = frame['outcome'].astype(int)
    groups = frame['participant_id']
    predictions = np.zeros(len(frame))
    for (train_index, test_index) in GroupKFold(n_splits=5).split(features, target, groups):
        if target.iloc[test_index].nunique() < 2 or target.iloc[train_index].nunique() < 2:
            return {'does_not_meet_target'}
        model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))
        model.fit(features.iloc[train_index], target.iloc[train_index])
        predictions[test_index] = model.predict_proba(features.iloc[test_index])[:, 1]
    auc = float(roc_auc_score(target, predictions))
    return {'meets_target' if auc >= reference['auc_threshold'] else 'does_not_meet_target'}

def _normalization(frame: pd.DataFrame, reference: dict[str, Any]) -> set[str]:
    normalized = frame.assign(rate=frame['count'] / frame['exposure_total'])
    (effect, p_value) = _two_group_difference(normalized, 'rate')
    return _answer(effect, p_value)

def _subgroup(frame: pd.DataFrame, reference: dict[str, Any]) -> set[str]:
    effects: list[float] = []
    variances: list[float] = []
    for (_, subgroup) in frame.groupby('stratum'):
        (effect, _) = _two_group_difference(subgroup, 'outcome')
        effects.append(effect)
        treated = subgroup.loc[subgroup['exposure'] == 1, 'outcome']
        control = subgroup.loc[subgroup['exposure'] == 0, 'outcome']
        variances.append(float(treated.var(ddof=1) / len(treated) + control.var(ddof=1) / len(control)))
    weights = np.asarray(reference['weights'], dtype=float)
    effect = float(weights @ np.asarray(effects))
    standard_error = float(np.sqrt(weights ** 2 @ np.asarray(variances)))
    p_value = float(2 * stats.norm.sf(abs(effect / standard_error)))
    return _answer(effect, p_value)

def _post_selection(frame: pd.DataFrame, reference: dict[str, Any]) -> set[str]:
    outcomes = reference['outcomes']
    discovery = frame.loc[frame['phase'] == 'discovery']
    confirmation = frame.loc[frame['phase'] == 'confirmation']
    (_, discovery_p) = zip(*(_two_group_difference(discovery, outcome) for outcome in outcomes))
    selected = outcomes[int(np.argmin(discovery_p))]
    (effect, p_value) = _two_group_difference(confirmation, selected)
    return _answer(effect, p_value)
_EVALUATORS = {'multiple_testing': _multiple_testing, 'confounding': _confounding, 'group_validation': _group_validation, 'normalization': _normalization, 'subgroup': _subgroup, 'post_selection': _post_selection}

def resolve_simulation_frame(frame: pd.DataFrame, reference: dict[str, Any]) -> set[str]:
    return _EVALUATORS[reference['evaluator']](frame, reference)

def resolve_simulation_answers(data_path: Path, reference: dict[str, Any]) -> set[str]:
    return resolve_simulation_frame(pd.read_csv(data_path), reference)
