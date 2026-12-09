import sqlite3

import pytest

import dataFuncs
import modes
import problems
import settings


def _client_with_user(monkeypatch, tmp_path):
    userID = "test-user"
    database = tmp_path / f"{userID}.db"
    monkeypatch.setattr(dataFuncs, "getUserData", lambda requestedID: database)
    monkeypatch.setattr(
        settings,
        "settings",
        {userID: {"name": "Test User", "theme": settings.defaultSettings()}},
    )
    dataFuncs.initialize(userID)

    import app

    client = app.app.test_client()
    with client.session_transaction() as browser_session:
        browser_session["user_id"] = userID
    return client, database


def test_calculator_uses_problem_ids_and_supports_normal_expressions():
    problemID = problems.calcID(17, 5, "+")

    assert problems.loadProb(problemID) == "17 + 5"
    assert problems.solveProb(problems.loadProb(problemID)) == 22
    assert problems.calculate("2 + 3 * 4") == 14
    assert problems.calculate("5 / 2 + 0.5") == 3
    with pytest.raises(ValueError, match="divide by zero"):
        problems.calculate("1 / 0")
    assert problems.displayProb("8 - 3") == "8 - 3"
    assert problems.getUserAns("4.0") == 4


def test_generated_subtraction_is_nonnegative_and_division_uses_remainders(monkeypatch):
    values = iter([1, 9, 4, 3, 17, 5])
    monkeypatch.setattr(problems.random, "randint", lambda low, high: next(values))

    subtractionID = problems.genID()
    divisionID = problems.genID()

    assert problems.loadProb(subtractionID) == "9 - 4"
    assert problems.loadProb(divisionID) == "17 / 5"
    assert problems.getUserAns("3 R 2") == (3, 2)
    assert modes.ansChecker(divisionID, (3, 2)) == (True, "3 R 2")
    assert modes.ansChecker(divisionID, 3) == (False, "3 R 2")


def test_generated_checker_division_never_uses_zero_divisor(monkeypatch):
    values = iter([3, 0, 2])
    monkeypatch.setattr(problems.random, "randint", lambda low, high: next(values))

    problemID = problems.genID()

    assert problems.loadProb(problemID) == "1 / 2"


def test_negative_numbers_are_rejected_in_calculations_and_answers():
    with pytest.raises(ValueError, match="Negative numbers"):
        problems.calculate("2 - 3")
    with pytest.raises(ValueError, match="Negative numbers"):
        problems.calculate("-2 + 5")
    with pytest.raises(ValueError, match="Negative numbers"):
        problems.getUserAns("-1")


def test_calc_id_rejects_negative_subtraction_and_zero_divisors():
    with pytest.raises(ValueError, match="negative"):
        problems.calcID(2, 3, "-")
    with pytest.raises(ValueError, match="non-zero"):
        problems.calcID(2, 0, "/")
    with pytest.raises(ValueError, match="Invalid problem ID"):
        problems.loadProb("11213")


def test_memory_practice_rejects_legacy_negative_subtraction(monkeypatch, tmp_path):
    client, _ = _client_with_user(monkeypatch, tmp_path)
    dataFuncs.addLine("test-user", "bank", ["2 - 3", "11213"])

    response = client.post("/api/memory/practice", json={})

    assert response.status_code == 409
    assert "negative-answer problems" in response.json["error"]


def test_dataman_page_hosts_modes_on_calculator_and_equals_endpoint(monkeypatch, tmp_path):
    client, _ = _client_with_user(monkeypatch, tmp_path)
    page = client.get("/dataman").get_data(as_text=True)
    assert 'id="calculator-entry"' in page
    assert "autofocus" in page
    assert 'class="calculator-display"' in page
    assert 'id="problem-id"' in page
    assert 'id="practice-progress"' in page
    assert 'id="remainder-key"' in page
    assert 'placeholder="Type a calculation or answer"' not in page
    assert "Enter a calculation." not in page
    assert 'data-key="="' in page
    assert 'data-mode="checker"' in page
    assert 'data-mode="guesser"' in page
    assert 'data-mode="memory"' in page
    assert "Start / New" not in page

    response = client.post("/api/calculator", json={"expression": "2 + 3 * 4"})
    assert response.json == {"display": "14", "result": 14}
    response = client.post("/api/calculator", json={"expression": "2 - 3"})
    assert response.status_code == 400
    assert "Negative numbers" in response.json["error"]
    response = client.post("/api/calculator", json={"expression": "1 / 0"})
    assert response.status_code == 400
    assert "Cannot divide by zero" in response.json["error"]


def test_checker_start_returns_error_for_invalid_generated_division(monkeypatch, tmp_path):
    client, _ = _client_with_user(monkeypatch, tmp_path)
    monkeypatch.setattr(problems, "genID", lambda: "31120")

    response = client.post("/api/checker/new", json={})

    assert response.status_code == 400
    assert "Invalid problem ID" in response.json["error"]


def test_checker_rejects_zero_divisor_problem(monkeypatch, tmp_path):
    client, _ = _client_with_user(monkeypatch, tmp_path)
    with client.session_transaction() as browser_session:
        browser_session["checker_problem"] = "31120"

    response = client.post("/api/checker/check", json={"answer": "0"})

    assert response.status_code == 400
    assert "Invalid problem ID" in response.json["error"]


def test_checker_results_are_saved_and_shown_on_parent_dashboard(monkeypatch, tmp_path):
    client, database = _client_with_user(monkeypatch, tmp_path)
    problemID = problems.calcID(4, 3, "+")
    monkeypatch.setattr(problems, "genID", lambda: problemID)

    response = client.post("/api/checker/new", json={})
    assert response.status_code == 200
    assert response.json["problem"] == "4 + 3"
    assert response.json["problem_id"] == problemID
    assert client.post("/api/checker/check", json={"answer": "6"}).json["status"] == "incorrect"

    response = client.post("/api/checker/check", json={"answer": "7"})
    assert response.json == {
        "answer": 7,
        "saved": True,
        "status": "correct",
    }

    with sqlite3.connect(database) as connection:
        result = connection.execute(
            "SELECT answered, correct, accuracy FROM results"
        ).fetchone()
    assert result == (2, 1, 0.5)

    dashboard = client.get("/dashboard").get_data(as_text=True)
    assert "1 / 2" in dashboard
    assert "50%" in dashboard


def test_checker_accepts_division_quotient_and_remainder(monkeypatch, tmp_path):
    client, _ = _client_with_user(monkeypatch, tmp_path)
    problemID = problems.calcID(17, 5, "/")
    monkeypatch.setattr(problems, "genID", lambda: problemID)

    start = client.post("/api/checker/new", json={})
    assert start.json["problem"] == "17 / 5"
    response = client.post("/api/checker/check", json={"answer": "3 R 2"})

    assert response.json == {
        "answer": "3 R 2",
        "saved": True,
        "status": "correct",
    }


def test_memory_bank_and_number_guesser_save_practice_results(monkeypatch, tmp_path):
    client, database = _client_with_user(monkeypatch, tmp_path)
    problemID = problems.calcID(4, 3, "+")
    response = client.post("/api/memory/add", json={"id": problemID})
    assert response.status_code == 200
    assert response.json["problem"] == "4 + 3"
    memoryPage = client.get("/memorybank").get_data(as_text=True)
    assert "4 + 3" in memoryPage

    response = client.post("/api/memory/practice", json={})
    assert response.json["problem"] == "4 + 3"
    assert response.json["problem_id"] == problemID
    assert response.json["progress"] == "Problem 1 of 1"
    response = client.post("/api/memory/check", json={"answer": "7"})
    assert response.json["status"] == "complete"
    assert response.json["correct"] == 1

    import modes

    monkeypatch.setattr(
        modes, "numGuess", lambda: {"number": 10, "low": 2, "high": 50}
    )
    monkeypatch.setattr(modes.random, "randint", lambda low, high: 15)
    assert client.post("/api/guesser/new", json={}).json == {"high": 50, "low": 2}
    response = client.post("/api/guesser/check", json={"guess": "5"})
    assert response.json == {
        "high": 15,
        "hint": "Try a number between 5 and 15.",
        "low": 5,
        "status": "higher",
    }
    response = client.post("/api/guesser/check", json={"guess": "10"})
    assert response.json == {"answer": 10, "saved": True, "status": "correct"}

    dataFuncs.addMemorySet("test-user", 2, 1, 0.5, 6)
    resultsPage = client.get("/memorybank/results").get_data(as_text=True)
    assert resultsPage.index("#2") < resultsPage.index("#1")
    assert "Memory Bank Practice Results" in resultsPage

    with sqlite3.connect(database) as connection:
        rows = connection.execute(
            "SELECT answered, correct, accuracy FROM results ORDER BY num"
        ).fetchall()
    assert rows[0] == (1, 1, 1.0)
    assert rows[1] == (2, 1, 0.5)


def test_memory_practice_saves_one_aggregate_result_for_the_full_bank(monkeypatch, tmp_path):
    client, database = _client_with_user(monkeypatch, tmp_path)
    firstID = problems.calcID(4, 3, "+")
    secondID = problems.calcID(9, 2, "-")
    dataFuncs.addLine("test-user", "bank", ["4 + 3", firstID])
    dataFuncs.addLine("test-user", "bank", ["9 - 2", secondID])

    response = client.post("/api/memory/practice", json={})
    assert response.json["problem"] == "4 + 3"
    assert response.json["problem_id"] == firstID
    assert response.json["progress"] == "Problem 1 of 2"
    response = client.post("/api/memory/check", json={"answer": "0"})
    assert response.json["progress"] == "Problem 2 of 2"
    assert response.json["next_problem"] == "9 - 2"
    assert response.json["next_problem_id"] == secondID

    response = client.post("/api/memory/check", json={"answer": "7"})
    assert response.json["status"] == "complete"
    assert response.json["accuracy"] == 0.5
    assert response.json["answered"] == 2
    assert response.json["correct"] == 1

    with sqlite3.connect(database) as connection:
        saved = connection.execute(
            "SELECT answered, correct, accuracy FROM memory_sets"
        ).fetchone()
        results = connection.execute("SELECT COUNT(*) FROM results").fetchone()[0]
    assert saved == (2, 1, 0.5)
    assert results == 1


def test_existing_results_table_is_migrated_with_accuracy(monkeypatch, tmp_path):
    userID = "legacy-user"
    database = tmp_path / f"{userID}.db"
    monkeypatch.setattr(dataFuncs, "getUserData", lambda requestedID: database)
    with sqlite3.connect(database) as connection:
        connection.execute(
            "CREATE TABLE results (num INTEGER PRIMARY KEY, answered INTEGER, "
            "correct INTEGER, time FLOAT)"
        )

    dataFuncs.initialize(userID)

    with sqlite3.connect(database) as connection:
        columns = {row[1] for row in connection.execute("PRAGMA table_info(results)")}
    assert "accuracy" in columns
