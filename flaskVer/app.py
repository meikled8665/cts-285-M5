import os
import secrets
import sqlite3
import time
from uuid import uuid4

from flask import (
    Flask,
    abort,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

import dataFuncs
import modes
import problems
import settings

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY") or secrets.token_hex(32)
app.config["SESSION_COOKIE_HTTPONLY"] = True

THEME_COLOR_FIELDS = [
    ("color-primary", "Primary"),
    ("color-primary-dark", "Primary dark"),
    ("color-border", "Border"),
    ("color-muted", "Muted text"),
    ("color-surface", "Surface"),
    ("font", "Text"),
    ("bg", "Page background"),
]


@app.context_processor
def inject_template_context():
    userID = session.get("user_id")
    theme = settings.getTheme(userID)
    csrfToken = session.get("_csrf_token")
    if not csrfToken:
        csrfToken = secrets.token_urlsafe(32)
        session["_csrf_token"] = csrfToken
    return {"active_theme": theme, "csrf_token": csrfToken}


def _render_settings_page(
    profile=None,
    userID=None,
    error=None,
    notice=None,
    status=200,
):
    theme = settings.getTheme(userID)
    return render_template(
        "settings.html",
        active_page="settings",
        profile=profile,
        userID=userID,
        theme=theme,
        theme_color_fields=THEME_COLOR_FIELDS,
        theme_presets=settings.THEME_PRESETS,
        font_options=settings.FONT_OPTIONS,
        error=error,
        notice=notice,
    ), status


def _valid_csrf_token():
    expected = session.get("_csrf_token", "")
    supplied = request.form.get("csrf_token", "")
    return bool(expected and supplied and secrets.compare_digest(expected, supplied))


def _api_data():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValueError("Send a JSON object with the requested data.")
    return data


def _prepare_user_database(userID):
    database = dataFuncs.getUserData(userID)
    if not database.is_file():
        raise FileNotFoundError("Your saved-data database is missing.")
    dataFuncs.initialize(userID)


def _save_practice_result(answered, correct, accuracy, elapsed):
    userID = session.get("user_id")
    if userID is None:
        return False
    if not isinstance(settings.settings.get(userID), dict):
        raise ValueError("Sign in again before saving practice results.")
    _prepare_user_database(userID)
    dataFuncs.addLine(
        userID,
        "results",
        [answered, correct, accuracy, round(elapsed, 2)],
    )
    return True


def _save_memory_set(answered, correct, accuracy, elapsed):
    userID = session.get("user_id")
    if not isinstance(settings.settings.get(userID), dict):
        raise ValueError("Sign in again before saving practice results.")
    _prepare_user_database(userID)
    dataFuncs.addMemorySet(userID, answered, correct, accuracy, elapsed)


@app.post("/api/calculator")
def calculator_api():
    try:
        expression = _api_data().get("expression")
        if not isinstance(expression, str) or not expression.strip():
            raise ValueError("Enter a calculation first.")
        result = problems.calculate(expression)
    except ValueError as error:
        return jsonify(error=str(error)), 400
    return jsonify(result=result, display=problems.displayProb(result))


@app.post("/api/checker/new")
def checker_new_api():
    try:
        problemID = problems.genID()
        problem = problems.displayProb(problems.loadProb(problemID))
    except ValueError as error:
        return jsonify(error=str(error)), 400
    session["checker_problem"] = problemID
    session["checker_attempts"] = 0
    session["checker_started"] = time.perf_counter()
    return jsonify(
        problem=problem,
        problem_id=problemID,
    )


@app.post("/api/checker/check")
def checker_check_api():
    problemID = session.get("checker_problem")
    if not problemID:
        return jsonify(error="Start a new problem before submitting an answer."), 409
    try:
        answer = problems.getUserAns(_api_data().get("answer"))
        isCorrect, correctAnswer = modes.ansChecker(problemID, answer)
    except ValueError as error:
        return jsonify(error=str(error)), 400

    attempts = session.get("checker_attempts", 0) + 1
    session["checker_attempts"] = attempts
    if isCorrect or attempts >= 3:
        elapsed = time.perf_counter() - session.get("checker_started", time.perf_counter())
        try:
            saved = _save_practice_result(
                attempts,
                int(isCorrect),
                int(isCorrect) / attempts,
                elapsed,
            )
        except (FileNotFoundError, ValueError) as error:
            return jsonify(error=str(error)), 409
        session.pop("checker_problem", None)
        session.pop("checker_attempts", None)
        session.pop("checker_started", None)
        if isCorrect:
            return jsonify(status="correct", answer=correctAnswer, saved=saved)
        return jsonify(status="reveal", answer=correctAnswer, saved=saved)
    return jsonify(status="incorrect")


@app.post("/api/guesser/new")
def guesser_new_api():
    game = modes.numGuess()
    session["guesser_number"] = game["number"]
    session["guesser_low"] = game["low"]
    session["guesser_high"] = game["high"]
    session["guesser_attempts"] = 0
    session["guesser_started"] = time.perf_counter()
    return jsonify(low=game["low"], high=game["high"])


@app.post("/api/guesser/check")
def guesser_check_api():
    number = session.get("guesser_number")
    if number is None:
        return jsonify(error="Start a new guessing game first."), 409
    try:
        guess = problems.getUserAns(_api_data().get("guess"))
        if not isinstance(guess, int):
            raise ValueError("Enter a whole number.")
        low = session.get("guesser_low", 0)
        high = session.get("guesser_high", 100)
        if guess < low or guess > high:
            raise ValueError(f"Guess a number between {low} and {high}.")
    except ValueError as error:
        return jsonify(error=str(error)), 400

    attempts = session.get("guesser_attempts", 0) + 1
    session["guesser_attempts"] = attempts
    result = modes.checkGuess(guess, number, low, high)
    session["guesser_low"] = result["low"]
    session["guesser_high"] = result["high"]
    if result["status"] == "correct":
        elapsed = time.perf_counter() - session.get("guesser_started", time.perf_counter())
        try:
            saved = _save_practice_result(
                attempts,
                1,
                1.0 / attempts,
                elapsed,
            )
        except (FileNotFoundError, ValueError) as error:
            return jsonify(error=str(error)), 409
        session.pop("guesser_number", None)
        session.pop("guesser_low", None)
        session.pop("guesser_high", None)
        session.pop("guesser_attempts", None)
        session.pop("guesser_started", None)
        return jsonify(status="correct", answer=number, saved=saved)
    return jsonify(
        status=result["status"],
        low=result["low"],
        high=result["high"],
        hint=f"Try a number between {result['low']} and {result['high']}.",
    )


@app.post("/api/memory/add")
def memory_add_api():
    userID = session.get("user_id")
    if not isinstance(settings.settings.get(userID), dict):
        return jsonify(error="Sign in before saving problems to your Memory Bank."), 401
    try:
        _prepare_user_database(userID)
        problemID = _api_data().get("id")
        problem = problems.displayProb(problems.loadProb(problemID))
        dataFuncs.addLine(userID, "bank", [problem, str(problemID)])
    except ValueError as error:
        return jsonify(error=str(error)), 400
    except sqlite3.IntegrityError as error:
        return jsonify(error=str(error)), 409
    except FileNotFoundError as error:
        return jsonify(error=str(error)), 409
    return jsonify(status="added", problem=problem)


@app.post("/api/memory/remove")
def memory_remove_api():
    userID = session.get("user_id")
    if not isinstance(settings.settings.get(userID), dict):
        return jsonify(error="Sign in before editing your Memory Bank."), 401
    try:
        _prepare_user_database(userID)
        number = problems.getUserAns(_api_data().get("number"))
        if not isinstance(number, int) or number < 1:
            raise ValueError("Enter a valid problem number.")
        dataFuncs.delItem("bank", "num", number, userID)
    except ValueError as error:
        return jsonify(error=str(error)), 400
    except FileNotFoundError as error:
        return jsonify(error=str(error)), 409
    return jsonify(status="removed")


@app.post("/api/memory/practice")
def memory_practice_api():
    userID = session.get("user_id")
    if not isinstance(settings.settings.get(userID), dict):
        return jsonify(error="Sign in before practicing saved problems."), 401
    try:
        _prepare_user_database(userID)
        bank = modes.memBank(userID)
    except FileNotFoundError as error:
        return jsonify(error=str(error)), 409
    if not bank:
        return jsonify(error="Your Memory Bank is empty."), 409
    queue = [str(item["id"]) for item in bank]
    try:
        for problemID in queue:
            problems.loadProb(problemID)
    except ValueError:
        return jsonify(
            error=(
                "Remove invalid or negative-answer problems from your Memory Bank "
                "before starting practice."
            )
        ), 409
    session["memory_queue"] = queue
    session["memory_answered"] = 0
    session["memory_correct"] = 0
    session["memory_started"] = time.perf_counter()
    return jsonify(
        problem=problems.displayProb(problems.loadProb(queue[0])),
        problem_id=queue[0],
        progress=f"Problem 1 of {len(queue)}",
        total=len(queue),
    )


@app.post("/api/memory/check")
def memory_check_api():
    userID = session.get("user_id")
    queue = session.get("memory_queue")
    if not isinstance(settings.settings.get(userID), dict):
        return jsonify(error="Sign in before practicing saved problems."), 401
    if not isinstance(queue, list) or not queue:
        return jsonify(error="Choose a saved problem to practice first."), 409
    try:
        answer = problems.getUserAns(_api_data().get("answer"))
        problemID = queue.pop(0)
        isCorrect, correctAnswer = modes.ansChecker(problemID, answer)
    except ValueError as error:
        return jsonify(error=str(error)), 400
    session["memory_queue"] = queue
    session["memory_answered"] = session.get("memory_answered", 0) + 1
    session["memory_correct"] = session.get("memory_correct", 0) + int(isCorrect)
    if queue:
        return jsonify(
            status="correct" if isCorrect else "incorrect",
            answer=correctAnswer,
            next_problem=problems.displayProb(problems.loadProb(queue[0])),
            progress=(
                f"Problem {session['memory_answered'] + 1} of "
                f"{session['memory_answered'] + len(queue)}"
            ),
            next_problem_id=queue[0],
        )

    answered = session["memory_answered"]
    correct = session["memory_correct"]
    elapsed = time.perf_counter() - session.get("memory_started", time.perf_counter())
    accuracy = correct / answered if answered else 0
    try:
        _save_memory_set(answered, correct, accuracy, elapsed)
    except (FileNotFoundError, ValueError) as error:
        return jsonify(error=str(error)), 409
    for key in ("memory_queue", "memory_answered", "memory_correct", "memory_started"):
        session.pop(key, None)
    return jsonify(
        status="complete",
        answer=correctAnswer,
        answered=answered,
        correct=correct,
        accuracy=accuracy,
        time=round(elapsed, 2),
    )


@app.route("/")
def home_page():
    return render_template("index.html", active_page="home")


@app.route("/settings", methods=["GET", "POST"])
def settings_page():
    userID = session.get("user_id")
    profile = settings.settings.get(userID) if isinstance(userID, str) else None
    if not isinstance(profile, dict):
        if userID is not None:
            session.clear()
        userID = None
        profile = None

    if request.method == "POST":
        if not _valid_csrf_token():
            return _render_settings_page(
                profile,
                userID,
                error="Your form expired. Reload the page and try again.",
                status=400,
            )

        action = request.form.get("action")
        if profile is None:
            if action != "login":
                return _render_settings_page(
                    error="Sign in before changing settings.",
                    status=401,
                )

            name = request.form.get("name", "").strip()
            if not name or len(name) > 100:
                return _render_settings_page(
                    error="Enter a name between 1 and 100 characters.",
                    status=400,
                )

            matchingUserIDs = [
                storedUserID
                for storedUserID, storedProfile in settings.settings.items()
                if isinstance(storedProfile, dict)
                and isinstance(storedProfile.get("name"), str)
                and storedProfile["name"].strip().casefold() == name.casefold()
            ]
            for storedUserID in reversed(matchingUserIDs):
                if dataFuncs.getUserData(storedUserID).is_file():
                    session.clear()
                    session["user_id"] = storedUserID
                    return redirect(url_for("settings_page", welcome="1"))

            if matchingUserIDs:
                return _render_settings_page(
                    error=(
                        "A profile with that name exists, but its database is missing. "
                        "Its saved data cannot be restored."
                    ),
                    status=409,
                )

            userID = uuid4().hex
            while userID in settings.settings:
                userID = uuid4().hex

            dataFuncs.initialize(userID)
            settings.addUser(name, userID)
            session.clear()
            session["user_id"] = userID
            return redirect(url_for("settings_page", created="1"))

        if action == "logout":
            session.clear()
            return redirect(url_for("settings_page", logged_out="1"))

        if action == "theme":
            try:
                settings.updtSttngs(userID, request.form)
            except ValueError as error:
                return _render_settings_page(
                    profile,
                    userID,
                    error=str(error),
                    status=400,
                )
            return redirect(url_for("settings_page", saved="1"))

        if action == "theme-preset":
            try:
                settings.setThemePreset(
                    userID,
                    request.form.get("preset", ""),
                )
            except ValueError as error:
                return _render_settings_page(
                    profile,
                    userID,
                    error=str(error),
                    status=400,
                )
            return redirect(url_for("settings_page", saved="1"))

        if action == "theme-font":
            try:
                settings.updtFont(userID, request.form.get("font", ""))
            except ValueError as error:
                return _render_settings_page(
                    profile,
                    userID,
                    error=str(error),
                    status=400,
                )
            return redirect(url_for("settings_page", saved="1"))

        if action == "reset":
            if request.form.get("confirm") != "yes":
                return _render_settings_page(
                    profile,
                    userID,
                    error="Confirm that you want to reset your saved data.",
                    status=400,
                )
            if not dataFuncs.getUserData(userID).is_file():
                return _render_settings_page(
                    profile,
                    userID,
                    error="Your database is missing, so there is no data to reset.",
                    status=409,
                )
            dataFuncs.resetUserData(userID)
            return redirect(url_for("settings_page", reset="1"))

        if action == "delete":
            if request.form.get("confirm") != "yes":
                return _render_settings_page(
                    profile,
                    userID,
                    error="Confirm that you want to delete your profile.",
                    status=400,
                )
            database = dataFuncs.getUserData(userID)
            settings.removeUser(userID)
            database.unlink(missing_ok=True)
            session.clear()
            return redirect(url_for("settings_page", deleted="1"))

        return _render_settings_page(
            profile,
            userID,
            error="Unknown settings action.",
            status=400,
        )

    if profile is None:
        notice = (
            "Profile deleted."
            if request.args.get("deleted") == "1"
            else "Signed out."
            if request.args.get("logged_out") == "1"
            else None
        )
        return _render_settings_page(notice=notice)

    notice = (
        "Welcome back."
        if request.args.get("welcome") == "1"
        else "Profile created and signed in."
        if request.args.get("created") == "1"
        else "Theme saved."
        if request.args.get("saved") == "1"
        else "Saved data reset."
        if request.args.get("reset") == "1"
        else None
    )
    return _render_settings_page(profile, userID, notice=notice)


@app.route("/profile", methods=["GET", "POST"])
def profile_page():
    return redirect(
        url_for("settings_page"),
        code=303 if request.method == "POST" else 302,
    )


@app.route("/profile/<userID>")
def user_profile_page(userID):
    if session.get("user_id") != userID:
        abort(404)
    return redirect(url_for("settings_page"))


@app.route("/dataman")
def dataman_page():
    return render_template("dataman.html", active_page="dataman")


@app.route("/dashboard")
def dashboard_page():
    userID = session.get("user_id")
    profile = settings.settings.get(userID)
    results = []
    if isinstance(profile, dict) and dataFuncs.getUserData(userID).is_file():
        dataFuncs.initialize(userID)
        results = dataFuncs.loadTable("results", userID)

    activities = []
    for row in reversed(results):
        answered = row["answered"] or 0
        correct = row["correct"] or 0
        accuracy = row["accuracy"]
        if accuracy is None:
            accuracy = correct / answered if answered else 0
        activities.append({
            "number": row["num"],
            "answered": answered,
            "correct": correct,
            "accuracy": accuracy,
            "time": row["time"] or 0,
        })

    accuracies = [activity["accuracy"] for activity in activities]
    times = [activity["time"] for activity in activities]
    latest = activities[0] if activities else None
    stats = {
        "average_accuracy": sum(accuracies) / len(accuracies) if accuracies else None,
        "average_time": sum(times) / len(times) if times else None,
        "latest_score": latest,
        "latest_time": latest["time"] if latest else None,
    }
    return render_template(
        "dashboard.html",
        active_page="dashboard",
        signed_in=isinstance(profile, dict),
        stats=stats,
        recent_results=activities[:5],
    )


@app.route("/memorybank")
def memorybank_page():
    userID = session.get("user_id")
    bank = []
    if isinstance(settings.settings.get(userID), dict) and dataFuncs.getUserData(userID).is_file():
        dataFuncs.initialize(userID)
        bank = dataFuncs.loadTable("bank", userID)
    return render_template(
        "memorybank.html",
        active_page="memorybank",
        signed_in=isinstance(settings.settings.get(userID), dict),
        bank=bank,
    )


@app.route("/memorybank/results")
def memorybank_results_page():
    userID = session.get("user_id")
    profile = settings.settings.get(userID)
    practiceSets = []
    if isinstance(profile, dict) and dataFuncs.getUserData(userID).is_file():
        dataFuncs.initialize(userID)
        practiceSets = dataFuncs.loadTable("memory_sets", userID)
    return render_template(
        "memorybank_results.html",
        active_page="memorybank",
        signed_in=isinstance(profile, dict),
        practice_sets=practiceSets,
    )


if __name__ == "__main__":
    app.run(debug=True)