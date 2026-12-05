import pytest
from fastapi import HTTPException

from app.services import validate_status_transition


@pytest.mark.parametrize(
    ("current", "target"),
    [
        ("todo", "todo"),
        ("todo", "in_progress"),
        ("in_progress", "review"),
        ("review", "done"),
        ("done", "review"),
    ],
)
def test_valid_status_transitions(current: str, target: str) -> None:
    validate_status_transition(current, target)


@pytest.mark.parametrize(
    ("current", "target"),
    [
        ("todo", "done"),
        ("todo", "review"),
        ("done", "todo"),
        ("done", "in_progress"),
    ],
)
def test_invalid_status_transitions_raise_400(current: str, target: str) -> None:
    with pytest.raises(HTTPException) as exc:
        validate_status_transition(current, target)
    assert exc.value.status_code == 400
