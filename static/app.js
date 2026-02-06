const enemyGridEl = document.getElementById("enemyGrid");
const playerGridEl = document.getElementById("playerGrid");
const statusEl = document.getElementById("status");
const historyEl = document.getElementById("history");

const phaseEl = document.getElementById("phase");
const pShotsEl = document.getElementById("pShots");
const pAccEl = document.getElementById("pAcc");
const enemyLeftEl = document.getElementById("enemyLeft");

const cShotsEl = document.getElementById("cShots");
const cAccEl = document.getElementById("cAcc");
const youLeftEl = document.getElementById("youLeft");

const difficultyEl = document.getElementById("difficulty");
const newGameBtn = document.getElementById("newGameBtn");

const ROWS = 10;
const COLS = 10;

const enemyButtons = new Map();   // coord -> button
const playerButtons = new Map();  // coord -> button

function rcToCoord(r, c) {
  const letter = String.fromCharCode("A".charCodeAt(0) + r);
  return `${letter}${c + 1}`;
}

function setStatus(text) {
  statusEl.textContent = text;
}

function addHistoryLine(text, muted = false) {
  const li = document.createElement("li");
  li.textContent = text;
  if (muted) li.classList.add("muted");
  historyEl.prepend(li);
}

function renderGrid(container, map, clickable, onClick) {
  container.innerHTML = "";
  map.clear();

  const corner = document.createElement("div");
  corner.className = "corner";
  container.appendChild(corner);

  for (let c = 0; c < COLS; c++) {
    const hdr = document.createElement("div");
    hdr.className = "hdr";
    hdr.textContent = (c + 1).toString();
    container.appendChild(hdr);
  }

  for (let r = 0; r < ROWS; r++) {
    const rowHdr = document.createElement("div");
    rowHdr.className = "hdr";
    rowHdr.textContent = String.fromCharCode("A".charCodeAt(0) + r);
    container.appendChild(rowHdr);

    for (let c = 0; c < COLS; c++) {
      const coord = rcToCoord(r, c);
      const btn = document.createElement("button");
      btn.className = "cell";
      btn.type = "button";
      btn.dataset.coord = coord;
      btn.textContent = coord;

      if (!clickable) {
        btn.classList.add("ship"); // we’ll remove ship class for non-ship cells later
        btn.disabled = true;
      } else {
        btn.addEventListener("click", () => onClick(coord));
      }

      container.appendChild(btn);
      map.set(coord, btn);
    }
  }
}

function applyState(state) {
  phaseEl.textContent = state.phase;

  pShotsEl.textContent = state.computer.shots_taken_by_player;
  pAccEl.textContent = `${state.computer.accuracy_player}%`;
  enemyLeftEl.textContent = state.computer.remaining_cells;

  cShotsEl.textContent = state.player.shots_taken_by_computer;
  cAccEl.textContent = `${state.player.accuracy_computer}%`;
  youLeftEl.textContent = state.player.remaining_cells;

  // Difficulty reflects server (nice for demo)
  difficultyEl.value = state.difficulty;

  // Reset enemy grid visuals
  for (const btn of enemyButtons.values()) {
    btn.classList.remove("hit", "miss");
    btn.disabled = false;
  }

  // Reset player grid visuals
  for (const btn of playerButtons.values()) {
    btn.classList.remove("hit", "miss", "ship");
    btn.disabled = true; // never clickable
  }

  // Paint player ships (visible)
  for (const coord of state.player.ships) {
    const btn = playerButtons.get(coord);
    if (btn) btn.classList.add("ship");
  }

  // Player shots on enemy
  for (const coord of state.computer.hits_taken) {
    const btn = enemyButtons.get(coord);
    if (btn) {
      btn.classList.add("hit");
      btn.disabled = true;
    }
  }
  for (const coord of state.computer.misses_taken) {
    const btn = enemyButtons.get(coord);
    if (btn) {
      btn.classList.add("miss");
      btn.disabled = true;
    }
  }

  // Computer shots on player
  for (const coord of state.player.hits_taken) {
    const btn = playerButtons.get(coord);
    if (btn) btn.classList.add("hit");
  }
  for (const coord of state.player.misses_taken) {
    const btn = playerButtons.get(coord);
    if (btn) btn.classList.add("miss");
  }

  // Turn enforcement on client (UI only — server still enforces truth)
  const yourTurn = state.phase === "PLAYER_TURN";
  for (const btn of enemyButtons.values()) {
    if (btn.classList.contains("hit") || btn.classList.contains("miss")) continue;
    btn.disabled = !yourTurn || state.game_over;
  }

  if (state.game_over) {
    setStatus("Game over — start a new game.");
  } else if (yourTurn) {
    setStatus("Your turn: click a cell on Enemy Waters.");
  } else {
    setStatus("Computer is thinking…");
  }
}

async function loadState() {
  setStatus("Loading…");
  const res = await fetch("/state");
  const data = await res.json();
  if (!data.ok) {
    setStatus("Failed to load state.");
    return;
  }
  applyState(data.state);
}

async function newGame() {
  historyEl.innerHTML = "";
  setStatus("Starting new game…");
  const difficulty = difficultyEl.value;

  const res = await fetch("/new", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ difficulty })
  });

  const data = await res.json();
  if (!data.ok) {
    setStatus("Could not start new game.");
    return;
  }
  addHistoryLine(`New game started (difficulty: ${data.state.difficulty}).`, true);
  applyState(data.state);
}

async function fire(coord) {
  setStatus(`Firing at ${coord}…`);

  const res = await fetch("/fire", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ cell: coord })
  });

  const data = await res.json().catch(() => null);
  if (!res.ok) {
    setStatus(data?.error ? `Error: ${data.error}` : "Server error.");
    return;
  }

  const { result, state } = data;
  applyState(state);

  if (result.error === "not_your_turn") {
    addHistoryLine(`Blocked: tried to fire out of turn.`, true);
    setStatus("Not your turn (server enforced).");
    return;
  }
  if (result.error === "already") {
    addHistoryLine(`${coord}: already fired`, true);
    setStatus("Already fired there.");
    return;
  }

  // Two events per turn: player shot, then computer shot (unless game over)
  for (const ev of (result.events || [])) {
    if (ev.who === "player") {
      addHistoryLine(`You: ${ev.cell} → ${ev.status.toUpperCase()}`);
    } else {
      addHistoryLine(`Computer: ${ev.cell} → ${ev.status.toUpperCase()}`);
    }
  }

  if (state.game_over) {
    // last event message is winner text
    setStatus((result.events && result.events[result.events.length - 1]?.message) || "Game over.");
  }
}

newGameBtn.addEventListener("click", newGame);

// boot
renderGrid(enemyGridEl, enemyButtons, true, fire);
renderGrid(playerGridEl, playerButtons, false, () => {});
loadState();

