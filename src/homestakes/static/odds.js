/* Home Stakes - odds page: call /api/odds without a full page reload. */
(function () {
  "use strict";

  var form = document.getElementById("odds-form");
  var resultPanel = document.getElementById("odds-result");
  if (!form || !resultPanel) {
    return;
  }

  function splitCards(text) {
    return text
      .split(/[\s,]+/)
      .map(function (part) {
        return part.trim();
      })
      .filter(function (part) {
        return part.length > 0;
      });
  }

  function pct(value) {
    return (value * 100).toFixed(1) + "%";
  }

  function money(cents) {
    var sign = cents < 0 ? "-" : "";
    var amount = (Math.abs(cents) / 100).toLocaleString("en-US", {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    });
    return sign + "$" + amount;
  }

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) {
      node.className = className;
    }
    if (text !== undefined) {
      node.textContent = text;
    }
    return node;
  }

  function showError(message) {
    resultPanel.replaceChildren(el("div", "alert alert-error", message));
  }

  function renderResult(data) {
    var fragment = document.createDocumentFragment();

    var hero = el("div", "equity-hero");
    hero.append(el("span", "eyebrow", "Equity"));
    hero.append(el("span", "equity-big", pct(data.equity)));
    var street = data.street.charAt(0).toUpperCase() + data.street.slice(1);
    hero.append(
      el(
        "span",
        "muted",
        street +
          " · " +
          data.trials.toLocaleString("en-US") +
          " trials · ±" +
          pct(data.margin_of_error) +
          " margin of error",
      ),
    );
    fragment.append(hero);

    var metrics = el("div", "odds-metrics");
    [
      ["Win", data.win],
      ["Tie", data.tie],
      ["Lose", data.lose],
    ].forEach(function (pair) {
      var metric = el("div", "metric");
      metric.append(el("span", "metric-label", pair[0]));
      metric.append(
        el(
          "span",
          "metric-value",
          pair[1].toLocaleString("en-US") + " · " + pct(pair[1] / data.trials),
        ),
      );
      metrics.append(metric);
    });
    fragment.append(metrics);

    if (data.pot_odds) {
      var good = Boolean(data.pot_odds.worth_calling);
      var verdict = el("div", "verdict " + (good ? "verdict-good" : "verdict-bad"));
      verdict.append(
        el("strong", "", good ? "Call is priced in." : "Too expensive to call."),
      );
      verdict.append(
        el(
          "span",
          "",
          "Your equity " +
            pct(data.equity) +
            " vs required " +
            pct(data.pot_odds.required_equity) +
            ". Calling " +
            money(data.pot_odds.bet_to_call_cents) +
            " into a " +
            money(data.pot_odds.pot_before_bet_cents) +
            " pot (before the bet) " +
            (good ? "makes money" : "loses money") +
            " in the long run.",
        ),
      );
      fragment.append(verdict);
    }

    resultPanel.replaceChildren(fragment);
  }

  function buildPayload() {
    var payload = {
      hole: splitCards(form.hole.value),
      board: splitCards(form.board.value),
      opponents: Number(form.opponents.value || 1),
      trials: Number(form.trials.value || 20000),
    };

    var seedText = form.seed.value.trim();
    if (seedText !== "") {
      payload.seed = Number(seedText);
    }

    var potText = form.pot.value.trim();
    var betText = form.bet.value.trim();
    if (potText !== "" || betText !== "") {
      if (potText === "" || betText === "") {
        throw new Error("Enter both the pot and the bet to check pot odds.");
      }
      payload.pot_before_bet_cents = Math.round(
        Number(potText.replace(/[$,]/g, "")) * 100,
      );
      payload.bet_to_call_cents = Math.round(
        Number(betText.replace(/[$,]/g, "")) * 100,
      );
      if (
        !Number.isFinite(payload.pot_before_bet_cents) ||
        !Number.isFinite(payload.bet_to_call_cents)
      ) {
        throw new Error("Enter the pot and bet as dollar amounts.");
      }
    }

    if (
      !Number.isFinite(payload.opponents) ||
      !Number.isFinite(payload.trials) ||
      (payload.seed !== undefined && !Number.isFinite(payload.seed))
    ) {
      throw new Error("Opponents, trials and seed must be numbers.");
    }
    return payload;
  }

  form.addEventListener("submit", async function (event) {
    event.preventDefault();
    var submit = document.getElementById("odds-submit");
    var payload;
    try {
      payload = buildPayload();
    } catch (error) {
      showError(error.message);
      return;
    }

    if (submit) {
      submit.disabled = true;
      submit.textContent = "Dealing…";
    }
    resultPanel.replaceChildren(
      el("div", "result-empty", "Shuffling the deck and counting…"),
    );

    try {
      var response = await fetch("/api/odds", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      var body = await response.json().catch(function () {
        return {};
      });
      if (!response.ok) {
        var detail =
          typeof body.detail === "string"
            ? body.detail
            : "Could not calculate those odds.";
        showError(detail);
        return;
      }
      renderResult(body);
    } catch (error) {
      showError("The odds service could not be reached. Is the app still running?");
    } finally {
      if (submit) {
        submit.disabled = false;
        submit.textContent = "Calculate";
      }
    }
  });
})();
