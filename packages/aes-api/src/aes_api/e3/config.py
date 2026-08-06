"""S13 Execution Control — single source of truth for execution rules.

The budget rule was previously duplicated (frontend max=20, approve_plan >20,
PolicyEngine >20, HostExecutionRequest default 20, tests) which allowed the UI
to save 100 while the backend capped execution at 20 — a task created with a
budget of 100 could never run. Every consumer (frontend form, API schema,
profile validation, plan approval, PolicyEngine, supervisor) reads these
constants so the rule is unified.
"""

# Minimum and maximum model requests an execution profile may declare.
MIN_MODEL_REQUESTS = 1
MAX_MODEL_REQUESTS = 100
DEFAULT_MODEL_REQUESTS = 20


def validate_budget(value: int) -> str | None:
    """Return an actionable error string when the budget is illegal, else None."""
    try:
        number = int(value)
    except (TypeError, ValueError):
        return f"预算必须是 1–{MAX_MODEL_REQUESTS} 之间的整数"
    if number < MIN_MODEL_REQUESTS:
        return f"预算不能小于 {MIN_MODEL_REQUESTS}"
    if number > MAX_MODEL_REQUESTS:
        return (
            f"预算不能超过 {MAX_MODEL_REQUESTS}"
            "（统一预算上限，UI 在保存前已阻止；请调整后重试）"
        )
    return None
