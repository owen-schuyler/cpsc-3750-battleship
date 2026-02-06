from __future__ import annotations

import random
import uuid
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple

from flask import Flask, jsonify, make_response, render_template, request

app = Flask(__name__)

COOKIE_NAME = "battleship_sid"
GAMES: Dict[str, "GameState"] = {}

GRID_SIZE = 10
SHIP_SIZES = [5, 3, 2]


# -----------------------------
# Session helpers
# -----------------------------
def new_session_id() -> str:
    return uuid.uuid4().hex


def get_or_create_sid(resp=None) -> Tuple[str, bool]:
    sid = request.cookies.get(COOKIE_NAME)
    if sid and sid in GAMES:
        return sid, False

    sid = new_session_id()
    GAMES[sid] = GameState.new_game(difficulty="hunt")
    if resp is not None:
        resp.set_cookie(COOKIE_NAME, sid, httponly=True, samesite="Lax")
    return sid, True


# -----------------------------
# Coordinate helpers
# -----------------------------
def coord_to_rc(cell: str) -> Tuple[int, int]:
    cell = cell.strip().upper()
    if len(cell) < 2 or len(cell) > 3:
        raise ValueError("Bad coordinate length")
    row_char = cell[0]
    if row_char < "A" or row_char > "J":
        raise ValueError("Row must be A-J")
    num_part = cell[1:]
    if not num_part.isdigit():
        raise ValueError("Column must be 1-10")
    col_num = int(num_part)
    if col_num < 1 or col_num > 10:
        raise ValueError("Column must be 1-10")
    r = ord(row_char) - ord("A")
    c = col_num - 1
    return r, c


def rc_to_coord(r: int, c: int) -> str:
    return f"{chr(ord('A') + r)}{c + 1}"


def neighbors(cell: str) -> List[str]:
    r, c = coord_to_rc(cell)
    out = []
    for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
        rr, cc = r + dr, c + dc
        if 0 <= rr < GRID_SIZE and 0 <= cc < GRID_SIZE:
            out.append(rc_to_coord(rr, cc))
    return out


# -----------------------------
# Ship placement
# -----------------------------
def place_ships_randomly() -> Set[str]:
    occupied: Set[str] = set()
    for size in SHIP_SIZES:
        placed = False
        attempts = 0
        while not placed:
            attempts += 1
            if attempts > 5000:
                raise RuntimeError("Failed to place ships (unexpected)")

            horizontal = random.choice([True, False])
            if horizontal:
                r = random.randrange(GRID_SIZE)
                c0 = random.randrange(GRID_SIZE - size + 1)
                coords = {(r, c0 + i) for i in range(size)}
            else:
                c = random.randrange(GRID_SIZE)
                r0 = random.randrange(GRID_SIZE - size + 1)
                coords = {(r0 + i, c) for i in range(size)}

            cells = {rc_to_coord(r, c) for (r, c) in coords}
            if occupied.isdisjoint(cells):
                occupied |= cells
                placed = True
    return occupied


# -----------------------------
# Game State Machine + AI
# -----------------------------
PHASE_SETUP = "SETUP"
PHASE_PLAYER = "PLAYER_TURN"
PHASE_COMP = "COMPUTER_TURN"
PHASE_OVER = "GAME_OVER"


@dataclass
class GameState:
    # Truth state (server-owned)
    player_ships: Set[str] = field(default_factory=set)
    computer_ships: Set[str] = field(default_factory=set)

    # Shots: player -> computer
    player_hits: Set[str] = field(default_factory=set)
    player_misses: Set[str] = field(default_factory=set)

    # Shots: computer -> player
    computer_hits: Set[str] = field(default_factory=set)
    computer_misses: Set[str] = field(default_factory=set)

    # AI memory for hunt/target
    ai_targets: List[str] = field(default_factory=list)  # queue

    # Explicit state machine
    phase: str = PHASE_SETUP

    # Iteration 2: difficulty
    difficulty: str = "hunt"  # "random" or "hunt"

    @staticmethod
    def new_game(difficulty: str = "hunt") -> "GameState":
        gs = GameState(
            player_ships=place_ships_randomly(),
            computer_ships=place_ships_randomly(),
            difficulty=(difficulty if difficulty in {"random", "hunt"} else "hunt"),
            phase=PHASE_PLAYER,
        )
        return gs

    # Derived stats
    def shots_player(self) -> int:
        return len(self.player_hits) + len(self.player_misses)

    def shots_comp(self) -> int:
        return len(self.computer_hits) + len(self.computer_misses)

    def remaining_player_cells(self) -> int:
        return len(self.player_ships - self.computer_hits)

    def remaining_computer_cells(self) -> int:
        return len(self.computer_ships - self.player_hits)

    def accuracy_player(self) -> float:
        s = self.shots_player()
        return 0.0 if s == 0 else len(self.player_hits) / s

    def accuracy_comp(self) -> float:
        s = self.shots_comp()
        return 0.0 if s == 0 else len(self.computer_hits) / s

    def already_shot_by_player(self, cell: str) -> bool:
        return cell in self.player_hits or cell in self.player_misses

    def already_shot_by_comp(self, cell: str) -> bool:
        return cell in self.computer_hits or cell in self.computer_misses

    def public_state(self) -> Dict:
        # Important: never reveal computer ship locations.
        return {
            "phase": self.phase,
            "difficulty": self.difficulty,
            "ship_sizes": SHIP_SIZES,

            "player": {
                "ships": sorted(self.player_ships),  # player can see their own ships
                "hits_taken": sorted(self.computer_hits),
                "misses_taken": sorted(self.computer_misses),
                "remaining_cells": self.remaining_player_cells(),
                "shots_taken_by_computer": self.shots_comp(),
                "accuracy_computer": round(self.accuracy_comp() * 100, 1),
            },
            "computer": {
                "hits_taken": sorted(self.player_hits),
                "misses_taken": sorted(self.player_misses),
                "remaining_cells": self.remaining_computer_cells(),
                "shots_taken_by_player": self.shots_player(),
                "accuracy_player": round(self.accuracy_player() * 100, 1),
            },
            "game_over": self.phase == PHASE_OVER,
        }

    def _fire_at_computer(self, cell: str) -> Dict:
        if cell in self.computer_ships:
            self.player_hits.add(cell)
            msg = "Hit!"
            status = "hit"
        else:
            self.player_misses.add(cell)
            msg = "Miss."
            status = "miss"

        if self.remaining_computer_cells() == 0:
            self.phase = PHASE_OVER
            msg = "All enemy ships sunk! You win."
        return {"who": "player", "cell": cell, "status": status, "message": msg}

    def _fire_at_player(self, cell: str) -> Dict:
        if cell in self.player_ships:
            self.computer_hits.add(cell)
            msg = "Computer hit your ship!"
            status = "hit"

            # Iteration 2: Hunt/Target AI memory
            if self.difficulty == "hunt":
                for nb in neighbors(cell):
                    if not self.already_shot_by_comp(nb) and nb not in self.ai_targets:
                        self.ai_targets.append(nb)
        else:
            self.computer_misses.add(cell)
            msg = "Computer missed."
            status = "miss"

        if self.remaining_player_cells() == 0:
            self.phase = PHASE_OVER
            msg = "Your fleet has been sunk. You lose."
        return {"who": "computer", "cell": cell, "status": status, "message": msg}

    def _choose_computer_shot(self) -> str:
        # Candidate pool: any cell not shot by computer
        all_cells = [rc_to_coord(r, c) for r in range(GRID_SIZE) for c in range(GRID_SIZE)]
        remaining = [c for c in all_cells if not self.already_shot_by_comp(c)]

        if not remaining:
            # Should never happen before game-over
            return random.choice(all_cells)

        if self.difficulty == "hunt":
            # Target mode: if we have queued targets, use them first
            while self.ai_targets:
                candidate = self.ai_targets.pop(0)
                if not self.already_shot_by_comp(candidate):
                    return candidate

        # Random fallback (also used for difficulty == "random")
        return random.choice(remaining)

    def fire_turn(self, cell: str) -> Dict:
        """
        Player initiates /fire. Server enforces turn + resolves both shots (player then computer).
        """
        if self.phase == PHASE_OVER:
            return {"ok": True, "error": None, "events": [], "message": "Game is over."}

        if self.phase != PHASE_PLAYER:
            return {"ok": True, "error": "not_your_turn", "events": [], "message": "Not your turn."}

        if self.already_shot_by_player(cell):
            return {"ok": True, "error": "already", "events": [], "message": "You already fired there."}

        events = []

        # Player shot
        events.append(self._fire_at_computer(cell))
        if self.phase == PHASE_OVER:
            return {"ok": True, "error": None, "events": events, "message": events[-1]["message"]}

        # Computer shot (server decides)
        self.phase = PHASE_COMP
        comp_cell = self._choose_computer_shot()
        events.append(self._fire_at_player(comp_cell))

        if self.phase != PHASE_OVER:
            self.phase = PHASE_PLAYER

        return {"ok": True, "error": None, "events": events, "message": "Turn resolved."}


# -----------------------------
# Routes
# -----------------------------
@app.get("/")
def index():
    resp = make_response(render_template("index.html"))
    get_or_create_sid(resp)
    return resp


@app.get("/state")
def state():
    resp = make_response()
    sid, _ = get_or_create_sid(resp)
    return jsonify({"ok": True, "state": GAMES[sid].public_state()})


@app.post("/new")
def new_game():
    resp = make_response()
    sid, _ = get_or_create_sid(resp)
    data = request.get_json(silent=True) or {}
    difficulty = (data.get("difficulty") or "hunt").strip().lower()
    GAMES[sid] = GameState.new_game(difficulty=difficulty)
    return jsonify({"ok": True, "state": GAMES[sid].public_state()})


@app.post("/fire")
def fire():
    resp = make_response()
    sid, _ = get_or_create_sid(resp)
    game = GAMES[sid]

    data = request.get_json(silent=True) or {}
    cell = (data.get("cell") or "").strip()

    try:
        r, c = coord_to_rc(cell)
        cell_norm = rc_to_coord(r, c)
    except ValueError as e:
        return jsonify({"ok": False, "error": str(e)}), 400

    result = game.fire_turn(cell_norm)
    return jsonify({"ok": True, "result": result, "state": game.public_state()})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5050, debug=True)
