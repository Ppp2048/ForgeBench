"""Nominate Click features from the verified repository snapshot."""

from ..click_features import FEATURES
from .patterns import ac, cand


def p_click(context):
    candidates = []
    for feature in FEATURES:
        if feature.target not in context.ix.symbols:
            continue
        lines = context.src.symbol_seg(feature.target)
        if not lines or any(feature.capability in line for _, line in lines):
            continue
        component = context.comp_symbol(feature.target, "modify", feature.problem)
        candidates.append(cand(
            pattern=feature.pattern, family=feature.pattern, category=feature.category,
            entity=feature.symbol, name=feature.title, user_problem=feature.problem,
            behavior={"summary": feature.problem, "interface": {"python": feature.interface}},
            acceptance_criteria=[ac(i, *case, check="unit") for i, case in enumerate(feature.criteria, 1)],
            components=[component],
            references=[component["evidence"]],
            precondition={"missing": feature.capability, "at": feature.target},
            scope_class="library",
        ))
    return candidates
