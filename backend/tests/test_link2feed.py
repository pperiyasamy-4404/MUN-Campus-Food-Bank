"""The pretend Link2Feed (app/link2feed.py): the same answers the real one will give, from made-up people."""

from datetime import date
from pathlib import Path

import pytest

from app.config import config
from app.link2feed import CAMPUS_FOOD_BANK, PretendLink2Feed, get_link2feed

MCP = "123456789012"
MUN_NUMBER = "202312345"


def test_finding_someone_by_their_mcp():
    link2feed = PretendLink2Feed()
    client_id = link2feed.add_person(MCP, MUN_NUMBER, "priya@example.com", household_size=2)

    found = link2feed.find_by_mcp(MCP)

    assert found.client_id == client_id
    assert found.mun_number == MUN_NUMBER
    assert found.email == "priya@example.com"
    assert found.household_size == 2


def test_an_mcp_nobody_has():
    link2feed = PretendLink2Feed()
    link2feed.add_person(MCP, MUN_NUMBER, "priya@example.com")

    assert link2feed.find_by_mcp("999999999999") is None


def test_an_answer_never_prints_the_mun_number_or_email():
    """A stray print or a crash report shows the record's number, never who it is (L2)."""
    link2feed = PretendLink2Feed()
    link2feed.add_person(MCP, MUN_NUMBER, "priya@example.com")

    shown = repr(link2feed.find_by_mcp(MCP))

    assert MUN_NUMBER not in shown
    assert "priya" not in shown
    assert "L2F-" in shown


def test_the_last_visit_is_the_latest_at_any_food_bank():
    link2feed = PretendLink2Feed()
    client_id = link2feed.add_person(
        MCP,
        MUN_NUMBER,
        "priya@example.com",
        visits=((date(2026, 11, 5), "Another food bank"), (date(2026, 10, 1), CAMPUS_FOOD_BANK)),
    )

    assert link2feed.last_visit(client_id) == date(2026, 11, 5)


def test_someone_with_no_visits():
    link2feed = PretendLink2Feed()
    client_id = link2feed.add_person(MCP, MUN_NUMBER, "priya@example.com")

    assert link2feed.last_visit(client_id) is None


def test_saving_a_visit():
    link2feed = PretendLink2Feed()
    client_id = link2feed.add_person(MCP, MUN_NUMBER, "priya@example.com", visits=((date(2026, 10, 1), "Another food bank"),))

    link2feed.save_visit(client_id, date(2026, 11, 12))

    assert link2feed.visits_of(client_id) == [(date(2026, 10, 1), "Another food bank"), (date(2026, 11, 12), CAMPUS_FOOD_BANK)]
    assert link2feed.last_visit(client_id) == date(2026, 11, 12)


def test_saving_a_visit_twice_is_one_visit():
    """A volunteer trying again after our side failed mustn't give them two visits that day."""
    link2feed = PretendLink2Feed()
    client_id = link2feed.add_person(MCP, MUN_NUMBER, "priya@example.com")

    link2feed.save_visit(client_id, date(2026, 11, 12))
    link2feed.save_visit(client_id, date(2026, 11, 12))

    assert link2feed.visits_of(client_id) == [(date(2026, 11, 12), CAMPUS_FOOD_BANK)]


def test_a_number_link2feed_never_gave():
    link2feed = PretendLink2Feed()

    with pytest.raises(LookupError):
        link2feed.last_visit("L2F-99999")


def test_the_file_is_shared(tmp_path: Path):
    """The demo writes the people, and the server, reading the same file, finds them."""
    file = tmp_path / "pretend_link2feed.json"
    PretendLink2Feed(file).add_person(MCP, MUN_NUMBER, "priya@example.com")
    client_id = PretendLink2Feed(file).find_by_mcp(MCP).client_id

    PretendLink2Feed(file).save_visit(client_id, date(2026, 11, 12))

    assert PretendLink2Feed(file).last_visit(client_id) == date(2026, 11, 12)
    # Written next to it and swapped in, so nothing is left over.
    assert [one.name for one in tmp_path.iterdir()] == ["pretend_link2feed.json"]


def test_no_file_yet_means_nobody(tmp_path: Path):
    assert PretendLink2Feed(tmp_path / "not-made-yet.json").find_by_mcp(MCP) is None


def test_starting_empty(tmp_path: Path):
    link2feed = PretendLink2Feed(tmp_path / "pretend_link2feed.json")
    link2feed.add_person(MCP, MUN_NUMBER, "priya@example.com")

    link2feed.start_empty()

    assert link2feed.find_by_mcp(MCP) is None


def test_the_server_uses_the_file_in_the_config(tmp_path: Path, monkeypatch):
    file = tmp_path / "server.json"
    monkeypatch.setattr(config, "pretend_link2feed_file", str(file))
    PretendLink2Feed(file).add_person(MCP, MUN_NUMBER, "priya@example.com")

    assert get_link2feed().find_by_mcp(MCP) is not None
