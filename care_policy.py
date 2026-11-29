"""Transparent care priorities; no automatic mutations."""
def care_details(age, issues, stale_prs, state="active", target_days=30):
    if state != "active" or age is None:
        return None
    if target_days <= 0:
        raise ValueError("target_days must be positive")
    factors = {
        "inactivity": round(60 * min(max(age, 0)/target_days, 1), 2),
        "backlog": round(25 * min(max(issues, 0)/25, 1), 2),
        "stale_prs": round(15 * min(max(stale_prs, 0)/5, 1), 2),
    }
    total = round(sum(factors.values()), 1)
    reason = max(factors, key=factors.get) if total else "none"
    return {"score": total, "factors": factors, "reason": reason}
