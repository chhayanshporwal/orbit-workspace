from datetime import datetime, timedelta, timezone
from services.algorithms import (
    calculate_urgency_score,
    workload_balancer,
    batch_assign_tasks,
)


# ==========================================
# ALGORITHM 1: SMART URGENCY TESTS
# ==========================================
def test_urgency_score_past_due():
    now = datetime.now(timezone.utc)
    # A High priority task that is past due should max out at 100
    score = calculate_urgency_score("High", now - timedelta(hours=2))
    assert score == 100.0


def test_urgency_score_future_base():
    now = datetime.now(timezone.utc)
    # A Low priority task due in 10 days should just return its base score (10.0)
    score = calculate_urgency_score("Low", now + timedelta(days=10))
    assert score == 10.0


def test_urgency_score_escalation():
    now = datetime.now(timezone.utc)
    # A Medium task due in 12 hours should score higher than a Medium task due in 4 days
    urgent_score = calculate_urgency_score("Medium", now + timedelta(hours=12))
    relaxed_score = calculate_urgency_score("Medium", now + timedelta(days=4))
    assert urgent_score > relaxed_score


# ==========================================
# ALGORITHM 2: WORKLOAD BALANCER TESTS
# ==========================================
def test_workload_balancer_selects_free_user():
    now = datetime.now(timezone.utc)
    workloads = [
        # User 1 has a highly urgent task
        {
            "user_id": 1,
            "tasks": [{"priority": "High", "due_date": now + timedelta(hours=5)}],
        },
        # User 2 has absolutely no tasks
        {"user_id": 2, "tasks": []},
    ]

    best_user = workload_balancer(workloads)

    # The balancer MUST select User 2 because they have 0 workload
    assert best_user == 2


def test_workload_balancer_tie_breaker():
    now = datetime.now(timezone.utc)
    future_date = now + timedelta(days=10)
    workloads = [
        # User 1 has TWO low priority tasks
        {
            "user_id": 1,
            "tasks": [
                {"priority": "Low", "due_date": future_date},
                {"priority": "Low", "due_date": future_date},
            ],
        },
        # User 2 has ONE low priority task
        {"user_id": 2, "tasks": [{"priority": "Low", "due_date": future_date}]},
    ]

    best_user = workload_balancer(workloads)

    # Both users have low urgency, but User 2 has fewer total tasks, so they should win
    assert best_user == 2


def test_workload_balancer_empty_state():
    # If there are no users in the workspace, it should safely return None
    assert workload_balancer([]) is None


# ==========================================
# ALGORITHM 3: BATCH WORKLOAD BALANCER (MIN-HEAP) TESTS
# ==========================================
def test_batch_assign_tasks_balances_sequentially():
    now = datetime.now(timezone.utc)
    future_date = now + timedelta(days=10)
    workloads = [
        {"user_id": 1, "tasks": [{"priority": "High", "due_date": future_date}]},
        {"user_id": 2, "tasks": []},
        {"user_id": 3, "tasks": [{"priority": "Low", "due_date": future_date}]},
    ]
    tasks_to_assign = [
        {"priority": "Low", "due_date": future_date},  # 10.0 -> User 2 (0.0 -> 10.1)
        {
            "priority": "Medium",
            "due_date": future_date,
        },  # 40.0 -> User 2 or 3 (both 10.1, user_id 2 < 3 -> User 2 becomes 50.2)
        {"priority": "Low", "due_date": future_date},  # 10.0 -> User 3 (10.1 -> 20.2)
        {"priority": "Low", "due_date": future_date},  # 10.0 -> User 3 (20.2 -> 30.3)
    ]

    assignments = batch_assign_tasks(workloads, tasks_to_assign)
    assert assignments == [2, 2, 3, 3]


def test_batch_assign_tasks_matches_iterative_workload_balancer():
    now = datetime.now(timezone.utc)
    workloads = [
        {
            "user_id": 10,
            "tasks": [{"priority": 4, "due_date": now + timedelta(hours=10)}],
        },
        {
            "user_id": 20,
            "tasks": [{"priority": 1, "due_date": now + timedelta(days=5)}],
        },
        {"user_id": 30, "tasks": []},
    ]
    tasks_to_assign = [
        {"priority": 5, "due_date": now + timedelta(hours=2)},
        {"priority": 3, "due_date": now + timedelta(days=2)},
        {"priority": 1, "due_date": None},
        {"priority": 2, "due_date": now + timedelta(days=4)},
    ]

    batch_result = batch_assign_tasks(workloads, tasks_to_assign)

    iterative_workloads = [
        {"user_id": w["user_id"], "tasks": list(w["tasks"])} for w in workloads
    ]
    iterative_result = []
    for t in tasks_to_assign:
        uid = workload_balancer(iterative_workloads)
        iterative_result.append(uid)
        for uw in iterative_workloads:
            if uw["user_id"] == uid:
                uw["tasks"].append(t)
                break

    assert batch_result == iterative_result


def test_batch_assign_tasks_empty_inputs():
    assert batch_assign_tasks([], [{"priority": 1, "due_date": None}]) == [None]
    assert batch_assign_tasks([{"user_id": 1, "tasks": []}], []) == []
    assert batch_assign_tasks([], []) == []
