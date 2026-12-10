"""The task status rules, in one place. No database code here."""

from errors import RuleError

STATUSES = {
    "backlog": "Backlog",
    "in_progress": "In Progress",
    "in_review": "In Review",
    "blocked": "Blocked",
    "done": "Done",
}

# Allowed moves from each status. "blocked" is missing on purpose: a blocked
# task can only go back to the status it was blocked from.
MOVES = {
    "backlog": ["in_progress"],
    "in_progress": ["in_review", "blocked"],
    "in_review": ["done", "blocked"],
    "done": ["in_progress"],  # reopening
}


def legal_moves(task, has_unfinished_blockers):
    """The statuses this task may move to now. The page shows only these."""
    if task["status"] == "blocked":
        return [task["blocked_from"]]
    moves = MOVES[task["status"]]
    if has_unfinished_blockers:
        moves = [status for status in moves if status != "done"]
    return moves


def check_move(task, target, unfinished_blockers):
    """Raise RuleError with the reason, unless the move is allowed."""
    if target not in STATUSES:
        raise RuleError("Choose a valid status.")
    allowed = legal_moves(task, bool(unfinished_blockers))
    if target in allowed:
        return
    current = STATUSES[task["status"]]
    if target == task["status"]:
        raise RuleError(f"The task is already {current}.")
    if target == "done" and task["status"] == "in_review":
        names = ", ".join(f"#{b['id']} {b['title']}" for b in unfinished_blockers)
        raise RuleError(f"Cannot move to Done while these blocking tasks are unfinished: {names}.")
    options = " or ".join(STATUSES[status] for status in allowed)
    raise RuleError(f"Cannot move from {current} to {STATUSES[target]}. It can go to {options}.")


def move_label(task, target):
    """Button text for a move."""
    if task["status"] == "blocked":
        return f"Unblock (back to {STATUSES[target]})"
    if task["status"] == "done":
        return "Reopen"
    if target == "blocked":
        return "Mark as Blocked"
    return f"Move to {STATUSES[target]}"