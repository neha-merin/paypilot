"""AIOps operational dashboard metrics for PayPilot (Member 5)."""

from datetime import datetime, timedelta, timezone

from database import get_all_tickets


def _parse_utc(timestamp: str | None) -> datetime | None:
    """Parse an ISO 8601 UTC timestamp string into a timezone-aware datetime."""
    if not isinstance(timestamp, str) or not timestamp.strip():
        return None
    normalized = timestamp.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def get_dashboard_metrics() -> dict:
    """Compute AIOps operational metrics from all stored tickets using UTC."""
    tickets = get_all_tickets()
    now = datetime.now(timezone.utc)
    cutoff_12h = now - timedelta(hours=12)
    cutoff_24h = now - timedelta(hours=24)

    total_tickets = len(tickets)
    resolved_tickets = 0
    pending_tickets = 0
    in_progress_tickets = 0
    escalated_tickets = 0
    resolved_last_12h = 0
    resolved_last_24h = 0
    sla_breached_tickets = 0
    resolution_durations_hours: list[float] = []
    priority_counts = {"P1": 0, "P2": 0, "P3": 0, "P4": 0}

    for ticket in tickets:
        priority = ticket.get("priority")
        if priority in priority_counts:
            priority_counts[priority] += 1

        status = ticket.get("status")
        created_dt = _parse_utc(ticket.get("created_at"))
        deadline_dt = _parse_utc(ticket.get("sla_deadline"))
        resolved_dt = _parse_utc(ticket.get("resolved_at"))

        if status == "resolved":
            resolved_tickets += 1
            if resolved_dt is not None:
                if cutoff_12h <= resolved_dt <= now:
                    resolved_last_12h += 1
                if cutoff_24h <= resolved_dt <= now:
                    resolved_last_24h += 1
                if created_dt is not None:
                    duration_hours = max(
                        0.0, (resolved_dt - created_dt).total_seconds() / 3600.0
                    )
                    resolution_durations_hours.append(duration_hours)
                if deadline_dt is not None and resolved_dt > deadline_dt:
                    sla_breached_tickets += 1
        else:
            if status == "pending":
                pending_tickets += 1
            elif status == "in_progress":
                in_progress_tickets += 1
            elif status == "escalated":
                escalated_tickets += 1

            if deadline_dt is not None and now > deadline_dt:
                sla_breached_tickets += 1

    average_resolution_hours = (
        round(sum(resolution_durations_hours) / len(resolution_durations_hours), 2)
        if resolution_durations_hours
        else 0.0
    )

    return {
        "total_tickets": int(total_tickets),
        "resolved_tickets": int(resolved_tickets),
        "pending_tickets": int(pending_tickets),
        "in_progress_tickets": int(in_progress_tickets),
        "escalated_tickets": int(escalated_tickets),
        "resolved_last_12h": int(resolved_last_12h),
        "resolved_last_24h": int(resolved_last_24h),
        "average_resolution_hours": float(average_resolution_hours),
        "sla_breached_tickets": int(sla_breached_tickets),
        "priority_counts": priority_counts,
    }
