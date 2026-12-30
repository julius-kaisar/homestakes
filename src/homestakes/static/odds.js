/* Home Stakes - odds page: rank + suit card picker and live /api/odds results. */
(function () {
  "use strict";

  var form = document.getElementById("odds-form");
  var resultPanel = document.getElementById("odds-result");
  var picker = document.getElementById("odds-picker");
  var hintEl = document.getElementById("odds-hint");
  var clearButton = document.getElementById("odds-clear");
  var holeInput = document.getElementById("odds-hole");
  var boardInput = document.getElementById("odds-board");
  var readEl = document.getElementById("odds-read");
  var readMade = document.getElementById("odds-read-made");
  var readDraws = document.getElementById("odds-read-draws");
  var readList = document.getElementById("odds-read-list");
  if (!form || !resultPanel || !picker) {
    return;
  }

  var SUITS = { s: "\u2660", h: "\u2665", d: "\u2666", c: "\u2663" };
  var SUIT_NAMES = { s: "spades", h: "hearts", d: "diamonds", c: "clubs" };
  var SUIT_ORDER = ["s", "h", "d", "c"];
  var RANKS = ["A", "K", "Q", "J", "T", "9", "8", "7", "6", "5", "4", "3", "2"];
  var RANK_TOKENS = {
    2: "2",
    3: "3",
    4: "4",
    5: "5",
    6: "6",
    7: "7",
    8: "8",
    9: "9",
    10: "T",
    T: "T",
    J: "J",
    Q: "Q",
    K: "K",
    A: "A",
  };
  var SLOT_NAMES = [
    "first hole card",
    "second hole card",
    "first flop card",
    "second flop card",
    "third flop card",
    "turn card",
    "river card",
  ];
  var FULL_HINT = "All seven cards are placed. Tap a card in a slot to remove it.";
  var EMPTY_HINT = "Tap a rank and a suit for your hand.";

  var state = { hole: [null, null], board: [], pickRank: null, pickSuit: null };
  var slotButtons = form.querySelectorAll(".slot[data-slot]");
  var rankButtons = form.querySelectorAll(".pick-rank[data-rank]");
  var suitButtons = form.querySelectorAll(".pick-suit[data-suit]");
  var timer = null;
  var requestSeq = 0;

  /* --- Card helpers ------------------------------------------------------ */

  function rankLabel(rank) {
    return rank === "T" ? "10" : rank;
  }

  function parseCardToken(token) {
    var text = String(token || "").trim();
    if (text.length < 2) {
      return null;
    }
    var rankRaw;
    var suitRaw;
    if (text.slice(0, 2) === "10") {
      rankRaw = "10";
      suitRaw = text.slice(2);
    } else {
      rankRaw = text.slice(0, 1);
      suitRaw = text.slice(1);
    }
    var rank = RANK_TOKENS[rankRaw.toUpperCase()];
    var suit = suitRaw.toLowerCase();
    if (
      !rank ||
      suitRaw.length !== 1 ||
      !Object.prototype.hasOwnProperty.call(SUITS, suit)
    ) {
      return null;
    }
    return rank + suit;
  }

  function splitTokens(text) {
    return String(text || "")
      .split(/[\s,]+/)
      .filter(function (part) {
        return part.length > 0;
      });
  }

  function allCards() {
    return state.hole.filter(Boolean).concat(state.board);
  }

  function nextSlot() {
    if (!state.hole[0]) {
      return { zone: "hole", index: 0 };
    }
    if (!state.hole[1]) {
      return { zone: "hole", index: 1 };
    }
    if (state.board.length < 5) {
      return { zone: "board", index: state.board.length };
    }
    return null;
  }

  function selectionMessage() {
    var holeCount = state.hole.filter(Boolean).length;
    if (holeCount < 2) {
      return EMPTY_HINT;
    }
    if (state.board.length === 1 || state.board.length === 2) {
      return (
        "A flop is three cards \u2014 " + (3 - state.board.length) + " more to go."
      );
    }
    return null;
  }

  /* --- DOM helpers ------------------------------------------------------- */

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

  function fieldValue(name) {
    var input = form.elements[name];
    return input ? String(input.value) : "";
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

  /* --- Rendering --------------------------------------------------------- */

  function initFromInputs() {
    var used = {};
    var holePlaced = 0;
    state.hole = [null, null];
    state.board = [];
    state.pickRank = null;
    state.pickSuit = null;

    splitTokens(holeInput ? holeInput.value : "").forEach(function (token) {
      var code = parseCardToken(token);
      if (code && holePlaced < 2 && !used[code]) {
        state.hole[holePlaced] = code;
        holePlaced += 1;
        used[code] = true;
      }
    });
    splitTokens(boardInput ? boardInput.value : "").forEach(function (token) {
      var code = parseCardToken(token);
      if (code && state.board.length < 5 && !used[code]) {
        state.board.push(code);
        used[code] = true;
      }
    });
  }

  function syncInputs() {
    if (holeInput) {
      holeInput.value = state.hole.filter(Boolean).join(" ");
    }
    if (boardInput) {
      boardInput.value = state.board.join(" ");
    }
  }

  function renderSlots() {
    var next = nextSlot();
    var nextIndex = next ? (next.zone === "hole" ? next.index : 2 + next.index) : -1;
    slotButtons.forEach(function (button) {
      var index = Number(button.dataset.slot);
      var card = index < 2 ? state.hole[index] : state.board[index - 2] || null;
      var red = Boolean(card) && (card.charAt(1) === "h" || card.charAt(1) === "d");
      button.disabled = !card;
      button.classList.toggle("filled", Boolean(card));
      button.classList.toggle("next", index === nextIndex);
      button.classList.toggle("red", red);
      button.replaceChildren();
      if (card) {
        var rank = el("span", "slot-rank", rankLabel(card.charAt(0)));
        var suit = el("span", "slot-suit", SUITS[card.charAt(1)]);
        suit.setAttribute("aria-hidden", "true");
        button.append(rank, suit);
        button.setAttribute("aria-label", "Remove " + card + " from " + SLOT_NAMES[index]);
        button.title = "Remove " + card;
      } else {
        button.setAttribute("aria-label", "Empty " + SLOT_NAMES[index] + " slot");
        button.removeAttribute("title");
      }
    });
  }

  function renderPicker() {
    var used = {};
    allCards().forEach(function (code) {
      used[code] = true;
    });

    rankButtons.forEach(function (button) {
      var rank = button.dataset.rank;
      var blocked = state.pickSuit
        ? Boolean(used[rank + state.pickSuit])
        : SUIT_ORDER.every(function (suit) {
            return used[rank + suit];
          });
      var on = state.pickRank === rank;
      button.disabled = blocked;
      button.classList.toggle("on", on);
      button.setAttribute("aria-pressed", on ? "true" : "false");
    });

    suitButtons.forEach(function (button) {
      var suit = button.dataset.suit;
      var blocked = state.pickRank
        ? Boolean(used[state.pickRank + suit])
        : RANKS.every(function (rank) {
            return used[rank + suit];
          });
      var on = state.pickSuit === suit;
      button.disabled = blocked;
      button.classList.toggle("on", on);
      button.setAttribute("aria-pressed", on ? "true" : "false");
    });
  }

  function renderHint(message) {
    if (!hintEl) {
      return;
    }
    if (message) {
      hintEl.textContent = message;
      return;
    }
    var holeCount = state.hole.filter(Boolean).length;
    var boardCount = state.board.length;
    if (state.pickRank && !state.pickSuit) {
      hintEl.textContent = "Now pick a suit for " + rankLabel(state.pickRank) + ".";
    } else if (!state.pickRank && state.pickSuit) {
      hintEl.textContent = "Now pick a rank for " + SUIT_NAMES[state.pickSuit] + ".";
    } else if (holeCount < 2) {
      hintEl.textContent = EMPTY_HINT;
    } else if (boardCount === 0) {
      hintEl.textContent = "Preflop. Add a flop (three cards) when it is dealt.";
    } else if (boardCount === 1 || boardCount === 2) {
      hintEl.textContent =
        "A flop is three cards \u2014 " + (3 - boardCount) + " more to go.";
    } else if (boardCount === 3) {
      hintEl.textContent = "Flop set. Add the turn and river if you have them.";
    } else if (boardCount === 4) {
      hintEl.textContent = "Turn set. Add the river if it has been dealt.";
    } else {
      hintEl.textContent = FULL_HINT;
    }
  }

  function hideRead() {
    if (readEl) {
      readEl.hidden = true;
    }
  }

  function showRead(hand, street) {
    if (!readEl || !readMade || !readDraws || !readList || !hand || !hand.made) {
      hideRead();
      return;
    }
    var serverRead = document.querySelector(".result-hand");
    if (serverRead) {
      serverRead.remove();
    }
    readMade.textContent = hand.made;
    var waiting = street === "flop" || street === "turn";
    readDraws.hidden = !waiting;
    readList.replaceChildren();
    if (waiting) {
      var draws = Array.isArray(hand.draws) ? hand.draws : [];
      if (draws.length === 0) {
        readList.append(el("span", "muted", "No draws yet."));
      } else {
        draws.forEach(function (draw, index) {
          if (index > 0) {
            readList.append(document.createTextNode(" "));
          }
          readList.append(
            el(
              "span",
              "hand-read-draw",
              draw.name +
                " \u2014 needs " +
                draw.needs +
                " (" +
                draw.outs +
                " outs)",
            ),
          );
        });
      }
    }
    readEl.hidden = false;
  }

  function renderAll() {
    renderSlots();
    renderPicker();
    syncInputs();
    hideRead();
    renderHint();
  }

  function showPlaceholder(message) {
    resultPanel.classList.remove("is-updating");
    hideRead();
    var wrapper = el("div", "result-empty");
    wrapper.append(el("p", "eyebrow", "Result"));
    wrapper.append(el("p", "", message));
    resultPanel.replaceChildren(wrapper);
  }

  function showError(message) {
    resultPanel.classList.remove("is-updating");
    var alert = el("div", "alert alert-error", message);
    alert.setAttribute("role", "alert");
    resultPanel.replaceChildren(alert);
  }

  function clearServerError() {
    var alert = document.querySelector(".main > .alert-error");
    if (alert) {
      alert.remove();
    }
  }

  function renderResult(data) {
    resultPanel.classList.remove("is-updating");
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
          " \u00b7 " +
          data.trials.toLocaleString("en-US") +
          " trials \u00b7 \u00b1" +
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
          pair[1].toLocaleString("en-US") + " \u00b7 " + pct(pair[1] / data.trials),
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
    showRead(data.hand, data.street);
  }

  /* --- API request ------------------------------------------------------- */

  function buildPayload() {
    var opponents = Number(fieldValue("opponents").trim());
    var trials = Number(fieldValue("trials").trim());
    if (!Number.isInteger(opponents) || opponents < 1 || opponents > 9) {
      throw new Error("Opponents must be a whole number between 1 and 9.");
    }
    if (!Number.isInteger(trials) || trials < 1000 || trials > 200000) {
      throw new Error("Trials must be a whole number between 1,000 and 200,000.");
    }

    var payload = {
      hole: state.hole.slice(),
      board: state.board.slice(),
      opponents: opponents,
      trials: trials,
    };

    var seedText = fieldValue("seed").trim();
    if (seedText !== "") {
      var seed = Number(seedText);
      if (!Number.isInteger(seed)) {
        throw new Error("Seed must be a whole number.");
      }
      payload.seed = seed;
    }

    var potText = fieldValue("pot").trim();
    var betText = fieldValue("bet").trim();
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
    return payload;
  }

  async function runCompute() {
    var mySeq = requestSeq;
    var message = selectionMessage();
    if (message) {
      showPlaceholder(message);
      return;
    }

    var payload;
    try {
      payload = buildPayload();
    } catch (error) {
      showError(error.message);
      return;
    }

    if (resultPanel.querySelector(".equity-hero")) {
      resultPanel.classList.add("is-updating");
    } else {
      showPlaceholder("Shuffling the deck and counting\u2026");
    }

    try {
      var response = await fetch("/api/odds", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      var body = await response.json().catch(function () {
        return {};
      });
      if (mySeq !== requestSeq) {
        return;
      }
      if (!response.ok) {
        var detail =
          typeof body.detail === "string"
            ? body.detail
            : "Could not calculate those odds.";
        showError(detail);
        return;
      }
      clearServerError();
      renderResult(body);
    } catch (error) {
      if (mySeq !== requestSeq) {
        return;
      }
      showError("The odds service could not be reached. Is the app still running?");
    }
  }

  function scheduleCompute(delay) {
    requestSeq += 1;
    if (timer) {
      clearTimeout(timer);
    }
    timer = setTimeout(
      function () {
        timer = null;
        runCompute();
      },
      delay === undefined ? 140 : delay,
    );
  }

  /* --- Picking cards ----------------------------------------------------- */

  function tryPlaceCard() {
    if (!state.pickRank || !state.pickSuit) {
      renderAll();
      return;
    }
    var code = state.pickRank + state.pickSuit;
    state.pickRank = null;
    state.pickSuit = null;
    var next = nextSlot();
    if (!next) {
      renderAll();
      renderHint(FULL_HINT);
      return;
    }
    if (next.zone === "hole") {
      state.hole[next.index] = code;
    } else {
      state.board.push(code);
    }
    renderAll();
    scheduleCompute();
  }

  /* --- Events ------------------------------------------------------------ */

  slotButtons.forEach(function (button) {
    button.addEventListener("click", function () {
      var index = Number(button.dataset.slot);
      if (index < 2) {
        if (!state.hole[index]) {
          return;
        }
        state.hole[index] = null;
      } else {
        var boardIndex = index - 2;
        if (boardIndex >= state.board.length) {
          return;
        }
        state.board.splice(boardIndex, 1);
      }
      renderAll();
      scheduleCompute();
    });
  });

  rankButtons.forEach(function (button) {
    button.addEventListener("click", function () {
      var rank = button.dataset.rank;
      state.pickRank = state.pickRank === rank ? null : rank;
      tryPlaceCard();
    });
  });

  suitButtons.forEach(function (button) {
    button.addEventListener("click", function () {
      var suit = button.dataset.suit;
      state.pickSuit = state.pickSuit === suit ? null : suit;
      tryPlaceCard();
    });
  });

  if (clearButton) {
    clearButton.addEventListener("click", function () {
      state.hole = [null, null];
      state.board = [];
      state.pickRank = null;
      state.pickSuit = null;
      requestSeq += 1;
      if (timer) {
        clearTimeout(timer);
        timer = null;
      }
      renderAll();
      clearServerError();
      showPlaceholder(EMPTY_HINT);
    });
  }

  ["opponents", "trials", "seed", "pot", "bet"].forEach(function (name) {
    var input = form.elements[name];
    if (!input) {
      return;
    }
    input.addEventListener("change", function () {
      scheduleCompute(100);
    });
  });

  form.addEventListener("submit", function (event) {
    event.preventDefault();
    requestSeq += 1;
    if (timer) {
      clearTimeout(timer);
      timer = null;
    }
    runCompute();
  });

  /* --- Start ------------------------------------------------------------- */

  initFromInputs();
  form.classList.add("js-picker");
  picker.hidden = false;
  renderAll();
})();
