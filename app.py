from __future__ import annotations

import random
import uuid
from dataclasses import dataclass, field
from typing import Dict, Set, Tuple

from flask import Flask, jsonify, make_response, render_template, request

app = Flask(__name__)

# -----------------------------
# In-memory server-side sessions (MVP)
# -----------------------------
COOKIE_NAME = "battleship_sid"
GAMES: Dict[str, "GameState"] = {}

GRID_SIZE = 10
SHIP_SIZES = [5, 3, 2]


def new_session_id() -> str:
    return uuid.uuid4().hex


def get_or_create_sid(resp=None) -> Tuple[str, bool]:
    sid = request.cookies.get(COOKIE_NAME)
    if sid and sid in GAMES:
        return sid, False

    sid = new_session_id()
    GAMES[sid] = GameState.new_game()
    if resp is not None:
        resp.set_cookie(COOKIE_NAME, sid, httponly=True, samesite="Lax")
    return sid, True


# -----------------------------
# Coordinate helpers
# -----------------------------
def coord_to_rc(cell: str) -> Tuple[int, int]:
    """
    Accepts 'A1'..'J10' (case-insensitive). Returns (row, col) 0-indexed.
    Raises ValueError if invalid.
    """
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


# -----------------------------
# Ship placement
# -----------------------------
def place_ships_randomly() -> Set[str]:
    """
    Places ships of sizes SHIP_SIZES on a 10x10 board without overlap.
    Returns a set of occupied coordinates in "A1" format.
    """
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
                c_start = random.randrange(GRID_SIZE - size + 1)
                coords = {(r, c_start + i) for i in range(size)}
            else:
                c = random.randrange(GRID_SIZE)
                r_start = random.randrange(GRID_SIZE - size + 1)
                coords = {(r_start + i, c) for i in range(size)}

            as_cells = {rc_to_coord(r, c) for (r, c) in coords}

            if occupied.isdisjoint(as_cells):
                occupied |= as_cells
                placed = True

    return occupied


@dataclass
class GameState:
    ships: Set[str] = field(default_factory=set)   # all ship cells
    hits: Set[str] = field(default_factory=set)    # fired cells that were hits
    misses: Set[str] = field(default_factory=set)  # fired cells that were misses
    game_over: bool = False

    @staticmethod
    def new_game() -> "GameState":
        return GameState(ships=place_ships_randomly())

    @property
    def shots(self) -> int:
        return len(self.hits) + len(self.misses)

    @property
    def hits_count(self) -> int:
        return len(self.hits)

    @property
    def misses_count(self) -> int:
        return len(self.misses)

    @property
    def ships_remaining_cells(self) -> int:
        return len(self.ships - self.hits)

    @property
    def accuracy(self) -> float:
        if self.shots == 0:
            return 0.0
        return self.hits_count / self.shots

    def fire(self, cell: str) -> Dict:
        if self.game_over:
            return {
                "status": "game_over",
                "cell": cell,
                "message": "Game is already over. Start a new game.",
            }

        if cell in self.hits or cell in self.misses:
            return {
                "status": "already",
                "cell": cell,
                "message": "You already fired there.",
            }

        if cell in self.ships:
            self.hits.add(cell)
            status = "hit"
            message = "Hit!"
        else:
            self.misses.add(cell)
            status = "miss"
            message = "Miss."

        if self.ships_remaining_cells == 0:
            self.game_over = True
            message = "All ships sunk! You win."

        return {"status": status, "cell": cell, "message": message}

    def public_state(self) -> Dict:
        return {
            "hits": sorted(self.hits),
            "misses": sorted(self.misses),
            "shots": self.shots,
            "hits_count": self.hits_count,
            "misses_count": self.misses_count,
            "accuracy": round(self.accuracy * 100, 1),
            "ships_remaining_cells": self.ships_remaining_cells,
            "game_over": self.game_over,
            "ship_sizes": SHIP_SIZES,
        }


# -----------------------------
# Routes
# -----------------------------
@app.get("/")
def index():
    resp = make_response(render_template("index.html"))
    get_or_create_sid(resp)
    return resp


@app.post("/new")
def new_game():
    resp = make_response()
    sid, _ = get_or_create_sid(resp)
    GAMES[sid] = GameState.new_game()
    return jsonify({"ok": True, "state": GAMES[sid].public_state()})


@app.get("/state")
def state():
    resp = make_response()
    sid, _ = get_or_create_sid(resp)
    return jsonify({"ok": True, "state": GAMES[sid].public_state()})


@app.post("/fire")
def fire():
    resp = make_response()
    sid, _ = get_or_create_sid(resp)
    game = GAMES[sid]

    data = request.get_json(silent=True) or {}
    cell = (data.get("cell") or "").strip()

    # Server validates (never trust the client)
    try:
        r, c = coord_to_rc(cell)
        cell_norm = rc_to_coord(r, c)
    except ValueError as e:
        return jsonify({"ok": False, "error": str(e)}), 400

    result = game.fire(cell_norm)
    return jsonify({"ok": True, "result": result, "state": game.public_state()})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
