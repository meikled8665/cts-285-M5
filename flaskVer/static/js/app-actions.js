(function () {
  "use strict";

  const status = document.createElement("div");
  status.id = "flask-action-status";
  status.setAttribute("role", "status");
  status.setAttribute("aria-live", "polite");
  status.style.cssText =
    "position:fixed;right:16px;bottom:16px;z-index:10000;max-width:min(360px,calc(100vw - 32px));" +
    "padding:12px 16px;border-radius:8px;background:#20293a;color:#fff;" +
    "box-shadow:0 6px 20px rgba(0,0,0,.25);font-family:Arial,sans-serif;font-size:14px;" +
    "display:none";
  document.body.appendChild(status);

  const screen = document.querySelector(".calculator-screen");
  const entry = document.querySelector("#calculator-entry");
  const remainderKey = document.querySelector("#remainder-key");
  const practiceProgress = document.querySelector("#practice-progress");
  const practiceProgressValue = document.querySelector("#practice-progress-value");
  const problemID = document.querySelector("#problem-id");
  const problemIDValue = document.querySelector("#problem-id-value");
  let currentMode = "calculator";
  let activeMode = null;
  let modePrompt = "";
  let justCalculated = false;

  function show(message) {
    status.textContent = message;
    status.style.display = "block";
  }

  function showScreen(message) {
    if (screen) screen.textContent = message;
    else show(message);
  }

  function showProblemID(id) {
    problemIDValue.textContent = id || "";
    problemID.hidden = !id;
  }

  function showPracticeProgress(progress) {
    practiceProgressValue.textContent = progress || "";
    practiceProgress.hidden = !progress;
  }

  function showModeScreen() {
    showScreen(modePrompt);
  }

  function clearEntry() {
    entry.value = "";
    justCalculated = false;
  }

  function updateModeButtons(mode) {
    document.querySelectorAll("[data-mode]").forEach((button) => {
      button.setAttribute("aria-pressed", String(button.dataset.mode === mode));
    });
  }

  async function api(url, body) {
    const response = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body || {}),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Request failed");
    return data;
  }

  function promptNumber(message) {
    const value = window.prompt(message);
    return value === null ? null : value.trim();
  }

  function saveNotice(result) {
    return result.saved === false ? " Sign in to save results." : "";
  }

  async function startMode(mode) {
    currentMode = mode;
    activeMode = null;
    modePrompt = "";
    clearEntry();
    const usesRemainders = mode === "checker" || mode === "memory";
    entry.inputMode = usesRemainders ? "text" : "decimal";
    remainderKey.hidden = !usesRemainders;
    showPracticeProgress("");
    showProblemID("");
    updateModeButtons(mode);
    if (mode === "calculator") {
      showScreen("");
      entry.focus();
      return;
    }

    try {
      if (mode === "checker") {
        const data = await api("/api/checker/new");
        activeMode = mode;
        showProblemID(data.problem_id);
        modePrompt = `${data.problem} =`;
      } else if (mode === "guesser") {
        const data = await api("/api/guesser/new");
        activeMode = mode;
        modePrompt = `Hint: ${data.low}-${data.high}`;
      } else if (mode === "memory") {
        const data = await api("/api/memory/practice");
        activeMode = mode;
        showPracticeProgress(data.progress);
        showProblemID(data.problem_id);
        modePrompt = `${data.problem} =`;
      }
      showModeScreen();
      entry.focus();
    } catch (error) {
      showScreen(error.message);
      entry.focus();
    }
  }

  async function submitEntry() {
    const answer = entry.value.trim();
    if (!answer) return;
    if (currentMode === "calculator") {
      try {
        const data = await api("/api/calculator", { expression: answer });
        entry.value = String(data.result);
        justCalculated = true;
        showScreen("");
      } catch (error) {
        showScreen(error.message);
        justCalculated = false;
      }
      return;
    }
    if (!activeMode) {
      showScreen("Press the selected mode button to start a new round.");
      return;
    }

    try {
      if (activeMode === "checker") {
        const result = await api("/api/checker/check", { answer });
        if (result.status === "incorrect") {
          clearEntry();
          modePrompt = `Try again: ${modePrompt}`;
          showModeScreen();
          return;
        }
        activeMode = null;
        clearEntry();
        showScreen(
          result.status === "correct"
            ? `Correct! Answer: ${result.answer}.${saveNotice(result)}`
            : `Attempts used. Correct answer: ${result.answer}.${saveNotice(result)}`
        );
      } else if (activeMode === "guesser") {
        const result = await api("/api/guesser/check", { guess: answer });
        clearEntry();
        if (result.status === "correct") {
          activeMode = null;
          showScreen(`Correct! The number was ${result.answer}.${saveNotice(result)}`);
        } else {
          modePrompt = result.hint;
          showModeScreen();
        }
      } else if (activeMode === "memory") {
        const result = await api("/api/memory/check", { answer });
        clearEntry();
        if (result.status === "complete") {
          activeMode = null;
          showScreen(
            `Practice set complete: ${result.correct} / ${result.answered} correct ` +
            `(${Math.round(result.accuracy * 100)}%). Results saved.`
          );
        } else {
          showPracticeProgress(result.progress);
          modePrompt = `${result.status === "correct" ? "Correct" : `Answer ${result.answer}`}. ` +
            `${result.next_problem} =`;
          showProblemID(result.next_problem_id);
          showModeScreen();
        }
      }
    } catch (error) {
      showScreen(error.message);
    }
  }

  function pressKey(key) {
    entry.focus();
    if (key === "=") {
      void submitEntry();
      return;
    }

    if (key === "C") {
      clearEntry();
      return;
    }

    if (activeMode) {
      if (
        /^[0-9]$/.test(key) ||
        key === "." ||
        key === "-" ||
        (key === "R" && (activeMode === "checker" || activeMode === "memory"))
      ) {
        if (justCalculated) clearEntry();
        entry.value += key;
        justCalculated = false;
      }
      return;
    }

    if (/^[0-9]$/.test(key)) {
      if (justCalculated) clearEntry();
      entry.value += key;
      justCalculated = false;
    } else if (key === ".") {
      if (justCalculated) clearEntry();
      const currentNumber = entry.value.split(/[+\-×÷]/).pop();
      if (!currentNumber.includes(".")) entry.value += currentNumber ? "." : "0.";
    } else if (["+", "-", "×", "÷"].includes(key)) {
      if (justCalculated) justCalculated = false;
      if (!entry.value && key !== "-") return;
      if (/[+\-×÷]$/.test(entry.value)) {
        entry.value = entry.value.slice(0, -1);
      }
      entry.value += key;
    }
    entry.focus();
  }

  document.addEventListener("click", (event) => {
    const target = event.target;
    if (!(target instanceof Element)) return;
    const keyButton = target.closest("[data-key]");
    if (keyButton) {
      pressKey(keyButton.dataset.key);
      return;
    }

    const modeButton = target.closest("[data-mode]");
    if (modeButton) {
      void startMode(modeButton.dataset.mode);
      return;
    }

    const actionButton = target.closest("[data-action]");
    if (!actionButton) return;
    const action = actionButton.dataset.action;

    if (action === "memory-add") {
      const id = promptNumber("Enter a problem ID:");
      if (!id) return;
      void api("/api/memory/add", { id })
        .then((data) => {
          show(`Added: ${data.problem}`);
          window.setTimeout(() => window.location.reload(), 300);
        })
        .catch((error) => show(error.message));
    } else if (action === "memory-remove") {
      const number = promptNumber("Enter the problem number:");
      if (!number) return;
      void api("/api/memory/remove", { number: Number(number) })
        .then(() => {
          show("Problem removed");
          window.setTimeout(() => window.location.reload(), 300);
        })
        .catch((error) => show(error.message));
    }
  });

  if (entry) {
    entry.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === "=") {
        event.preventDefault();
        void submitEntry();
      } else if (
        justCalculated &&
        (/^[0-9.]$/.test(event.key) || (activeMode && event.key === "-"))
      ) {
        entry.value = "";
        justCalculated = false;
      } else if (
        justCalculated &&
        ["+", "-", "*", "/", "×", "÷"].includes(event.key)
      ) {
        justCalculated = false;
      }
    });
  }

  document.addEventListener("keydown", (event) => {
    if (!screen || event.defaultPrevented) return;
    if (event.target === entry) return;
    if (
      event.target instanceof HTMLTextAreaElement ||
      event.target instanceof HTMLSelectElement ||
      event.target instanceof HTMLButtonElement ||
      (event.target instanceof HTMLElement && event.target.isContentEditable)
    ) {
      return;
    }

    if (event.key === "Enter" || event.key === "=") {
      event.preventDefault();
      void submitEntry();
    } else if (event.key === "Backspace") {
      event.preventDefault();
      entry.value = entry.value.slice(0, -1);
    } else if (event.key === "*") {
      event.preventDefault();
      pressKey("×");
    } else if (event.key === "/") {
      event.preventDefault();
      pressKey("÷");
    } else if (/^[0-9.+-]$/.test(event.key)) {
      event.preventDefault();
      pressKey(event.key);
    }
  });
})();
