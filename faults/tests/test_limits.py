import pytest

from controls import daemon
from controls.state import State


class Failure:
    def __init__(self):
        self.seconds = None

    def start(self, seconds):
        self.seconds = seconds

    def undo(self):
        self.seconds = None

    def is_present(self):
        return self.seconds is not None


@pytest.fixture
def failure(monkeypatch):
    failure = Failure()
    monkeypatch.setattr(daemon, "FAILURES", {"example": failure})
    return failure


@pytest.fixture
def controls(tmp_path, failure):
    controls = daemon.Controls(State(str(tmp_path / "state.json")))
    controls._orders.normal_seconds = lambda: 1000
    return controls


@pytest.mark.parametrize("command, seconds", [
    (["start", "example"], 300),
    (["start", "example", "--seconds", "20"], 20),
    (["start", "example", "--seconds", "600"], 300),
])
def test_the_command_breaks_the_store_for_at_most_five_minutes(controls, failure, command, seconds):
    controls.handle(command)

    assert failure.seconds == seconds
    assert controls.handle(["status"])["seconds_left"] <= seconds


def test_the_game_gets_ten_minutes(controls, failure):
    controls.handle_game(["start", "example"])

    assert failure.seconds == 600
    assert 595 <= controls.handle_game(["status"])["seconds_left"] <= 600


def test_the_game_can_reset(controls, failure):
    controls.handle_game(["start", "example"])
    controls.handle_game(["reset"])

    assert failure.seconds is None
    assert controls.handle_game(["status"])["failure"] is None


@pytest.mark.parametrize("command", [["start", "example", "--seconds", "9000"], ["orders", "clean"], ["other"]])
def test_the_game_can_do_nothing_else(controls, failure, command):
    with pytest.raises(daemon.Refused):
        controls.handle_game(command)
    assert failure.seconds is None


def test_the_check_sees_whether_a_fix_removed_the_cause(controls, failure):
    assert controls.handle(["check"]) == {"cause_present": False}
    controls.handle(["start", "example"])
    assert controls.handle(["check"]) == {"cause_present": True}
    failure.seconds = None
    assert controls.handle(["check"]) == {"cause_present": False}
    assert controls.handle(["status"])["failure"] == "example"
