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

  const calculatorScreen = document.querySelector(".calculator-screen");
  let expression = "";

  function show(message) {
    status.textContent = message;
    status.style.display = "block";
  }

  function showCalculator(message) {
    if (calculatorScreen) {
      calculatorScreen.textContent = message;
    } else {
      show(message);
    }
  }

  async function api(url, body) {
    const response = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body || {}),
    });
    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.error || "Request failed");
    }
    return data;
  }

  function promptNumber(message) {
    const value = window.prompt(message);
    return value === null ? null : value.trim();
  }

  async function action(label) {
    const normalized = label.replace(/➔|→/g, "").trim();

    if (normalized === "Home") window.location.assign("/");
    else if (normalized === "Dataman") window.location.assign("/dataman");
    else if (normalized === "Parent Dashboard") window.location.assign("/dashboard");
    else if (normalized === "Settings") window.location.assign("/settings");
    else if (normalized === "Memory Bank") window.location.assign("/memorybank");
    else if (normalized === "Back") window.history.back();
    else if (normalized === "Add Problem") {
      const id = promptNumber("Enter a problem ID:");
      if (id) {
        try {
          const data = await api("/api/memory/add", { id });
          show(`${data.status === "added" ? "Added" : "Added"}: ${data.problem}`);
          window.setTimeout(() => window.location.reload(), 300);
        } catch (error) {
          show(error.message);
        }
      }
    } else if (normalized === "Remove Problem") {
      const number = promptNumber("Enter the problem number:");
      if (number) {
        try {
          await api("/api/memory/remove", { number: Number(number) });
          show("Problem removed");
          window.setTimeout(() => window.location.reload(), 300);
        } catch (error) {
          show(error.message);
        }
      }
    } else if (normalized === "Practice Problems") {
      try {
        const data = await api("/api/memory/practice");
        const answer = promptNumber(`Solve ${data.problem} =`);
        if (answer !== null) {
          const result = await api("/api/memory/check", { answer });
          show(
            result.status === "correct"
              ? `Correct! Answer: ${result.answer}`
              : `Incorrect. Answer: ${result.answer}`
          );
        }
      } catch (error) {
        show(error.message);
      }
    } else if (normalized === "Checker" || normalized === "Answer") {
      try {
        const data = await api("/api/checker/new");
        let tryNumber = 0;
        while (tryNumber < 2) {
          const answer = promptNumber(`Solve ${data.problem} =`);
          if (answer === null) return;
          tryNumber += 1;
          const result = await api("/api/checker/check", { answer });
          if (result.status === "correct") {
            show(`Correct! Answer: ${result.answer}`);
            return;
          }
          if (result.status === "reveal") {
            show(`Correct answer: ${result.answer}`);
            return;
          }
          show("Not yet. Try again.");
        }
      } catch (error) {
        show(error.message);
      }
    } else if (normalized === "Guesser" || normalized === "Number") {
      try {
        const range = await api("/api/guesser/new");
        while (true) {
          const guess = promptNumber(`Guess a number between ${range.low} and ${range.high}:`);
          if (guess === null) return;
          try {
            const result = await api("/api/guesser/check", { guess });
            if (result.status === "correct") {
              show(`Correct! The number was ${result.answer}.`);
              return;
            }
            range.low = result.low;
            range.high = result.high;
            show(`Number is between ${range.low} and ${range.high}`);
          } catch (error) {
            show(error.message);
            return;
          }
        }
      } catch (error) {
        show(error.message);
      }
    } else if (/^[0-9]$/.test(normalized)) {
      expression += normalized;
      showCalculator(expression);
    } else if (["+", "-", "×", "÷"].includes(normalized)) {
      expression += normalized;
      showCalculator(expression);
    } else if (normalized === "=") {
      if (!expression) return;
      try {
        const data = await api("/api/calculator", { expression });
        showCalculator(String(data.result));
        expression = "";
      } catch (error) {
        showCalculator(error.message);
      }
    }
  }

  document.addEventListener("keydown", (event) => {
    if (
      !calculatorScreen ||
      event.defaultPrevented ||
      event.target instanceof HTMLInputElement ||
      event.target instanceof HTMLTextAreaElement ||
      event.target instanceof HTMLSelectElement ||
      (event.target instanceof HTMLElement && event.target.isContentEditable)
    ) {
      return;
    }

    let key = event.key;
    if (key === "*") key = "×";
    else if (key === "/") key = "÷";
    else if (key === "Enter" || key === "=") key = "=";
    else if (!/^[0-9]$/.test(key) && !["+", "-"].includes(key)) return;

    event.preventDefault();
    void action(key);
  });

  const labels = new Set([
    "Home", "Dataman", "Parent Dashboard", "Settings", "Memory Bank",
    "Back", "Add Problem", "Remove Problem", "Practice Problems",
    "Answer", "Checker", "Number", "Guesser", "=", "+", "-", "×", "÷",
    "0", "1", "2", "3", "4", "5", "6", "7", "8", "9"
  ]);

  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  const elements = [];
  let node;
  while ((node = walker.nextNode())) {
    const text = node.textContent.replace(/➔|→/g, "").trim();
    if (!labels.has(text)) continue;
    let target = node.parentElement;
    if (!target || target.closest("script,style")) continue;
    if (target.closest(".calculator-screen")) continue;
    elements.push([target, text]);
  }

  elements.forEach(([target, text]) => {
    target.setAttribute("role", "button");
    target.setAttribute("tabindex", "0");
    target.style.cursor = "pointer";
    target.addEventListener("click", (event) => {
      event.preventDefault();
      action(text);
    });
    target.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        action(text);
      }
    });
  });
})();
