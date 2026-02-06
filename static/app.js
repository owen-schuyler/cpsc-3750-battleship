const gridEl = document.getElementById("grid");
const statusEl = document.getElementById("status");
const historyEl = document.getElementById("history");

const hitsCountEl = document.getElementById("hitsCount");
const missesCountEl = document.getElementById("missesCount");
const shotsCountEl = document.getElementById("shotsCount");
const accuracyEl = document.getElementById("accuracy");
const shipsRemainingEl = document.getElementById("shipsRemaining");
const newGameBtn = document.getElementById("newGameBtn");

const ROWS = 10;
const COLS = 10;

const cellButtons = new Map(); // "A1" => button

function rcToCoord(r, c) {
  const letter = String.fromCharCode("A".charCodeAt(0) + r);
  return `${letter}${c + 1}`;
}

function addHistoryLine(text, muted = false) {
  const li = document.createElement("li");
  li.textContent = text;
  if (muted) li.classList.add("muted");
  historyEl.prepend(li);
}

function setStatus(text) {
  statusEl.textContent = text;
}

function renderGrid() {
  gridEl.innerHTML = "";
  cellButtons.clear();

  // top-left corner cell
  const corner = document.createElement("div");
  corner.className = "corner";
  corner.textContent = "";
  gridEl.appendChild(corner);

  // column headers 1..10
  for (let c = 0; c < COLS; c++) {
    const hdr = document.createElement("div");
    hdr.className = "hdr";
    hdr.textContent = (c + 1).toString();
    gridEl.appendChild(hdr);
  }

  // rows A..J + clickable buttons
  for (let r = 0; r < ROWS; r++) {
    const rowHdr = document.createElement("div");
    rowHdr.className = "hdr";
    rowHdr.textContent = String.fromCharCode("A".charCodeAt(0) + r);
    gridEl.appendChild(rowHdr);

    for (let c = 0; c < COLS; c++) {
      const coord = rcToCoord(r, c);

      const btn = document.createElement("button");
      btn.className = "cell";
      btn.type = "button";
      btn.dataset.coord = coord;
      btn.title = coord;
      btn.textContent = coord;

      btn.addEventListener("click", () => fire(coord));

      gridEl.appendChild(btn);
      cellButtons.set(coord, btn);
    }
  }
}

function applyState(state) {
  hitsCountEl.textContent = state.hits_count;
  missesCountEl.textContent = state.misses_count;
  shotsCountEl.textContent = state.shots;
  accuracyEl.textContent = `${state.accuracy}%`;
  shipsRemainingEl.textContent = state.ships_remaining_cells;

  // Reset buttons to "unknown"
  for (const btn of cellButtons.values()) {
    btn.classList.remove("hit", "miss");
    btn.disabled = false;
  }

  // Paint hits & misses (server truth)
  for (const coord of state.hits) {
    const btn = cellButtons.get(coord);
    if (btn) {
      btn.classList.add("hit");
      btn.disabled = true;
    }
  }

  for (const coord of state.misses) {
    const btn = cellButtons.get(coord);
    if (btn) {
      btn.classList.add("miss");
      btn.disabled = true;
    }
  }

  if (state.game_over) {
    setStatus("Game over — start a new game.");
    for (const btn of cellButtons.values()) {
      if (!btn.disabled) btn.disabled = true;
    }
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
  setStatus("Ready. Pick a coordinate.");
}

async function newGame() {
  setStatus("Starting new game…");
  historyEl.innerHTML = "";
  const res = await fetch("/new", { method: "POST" });
  const data = await res.json();
  if (!data.ok) {
    setStatus("Could not start new game.");
    return;
  }
  applyState(data.state);
  addHistoryLine("New game started.", true);
  setStatus("Ready. Fire away.");
}

async function fire(coord) {
  const btn = cellButtons.get(coord);
  if (!btn || btn.disabled) return;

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
  if (!data?.ok) {
    setStatus(data?.error || "Unknown error.");
    return;
  }

  const { result, state } = data;

  applyState(state);

  if (result.status === "hit") {
    addHistoryLine(`${result.cell}: HIT`);
    setStatus(result.message);
  } else if (result.status === "miss") {
    addHistoryLine(`${result.cell}: miss`);
    setStatus(result.message);
  } else if (result.status === "already") {
    addHistoryLine(`${result.cell}: already fired`, true);
    setStatus(result.message);
  } else if (result.status === "game_over") {
    addHistoryLine(`Game over.`, true);
    setStatus(result.message);
  } else {
    setStatus(result.message || "Done.");
  }
}

newGameBtn.addEventListener("click", newGame);

// boot
renderGrid();
loadState();
