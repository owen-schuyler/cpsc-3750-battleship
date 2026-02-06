# CPSC 3750 — Battleship V2+

This project is a web-based Battleship game developed using Flask (Python) on the server and HTML/CSS/JavaScript on the client.  
The focus of the project is **architecture, server-owned state, and meaningful iterative development**, not just UI polish.

The game was developed using vibe coding, with intentional decisions about what logic belongs on the server versus the client.

---

## Baseline Version (V1 — Not an Iteration)

The baseline version establishes a working Battleship game and serves as the foundation for later iterations.

**Baseline features:**
- Single-player Battleship against the computer
- One shared firing grid (A1–J10)
- Ships of size 2, 3, and 5
- Server-side random ship placement
- Player fires shots via the client
- Server validates hit/miss and tracks game state
- Immediate visual feedback (red = hit, green = miss)
- Scoreboard and turn history
- Game state stored on the server (session-based)
- Client renders server truth only

This version establishes the minimum functional game and **does not count as a major iteration**.

---

## Major Iteration 1 — Turn-Based Gameplay (V2)

### What changed
- Introduced **turn-based gameplay**
- After each player shot, the **computer fires back**
- Added **two grids**:
  - Enemy Waters (player fires here)
  - Player Fleet (computer fires here)
- Added **win/lose conditions** for both player and computer
- Server enforces turn order and prevents out-of-turn actions

### Why this counts as a major iteration
This iteration fundamentally changes game rules and behavior:
- The game is no longer a one-sided firing simulation
- The player can now lose
- Turn sequencing is enforced server-side
- Server resolves multiple actions per turn

This required new server logic, new state transitions, and a change in how the client interacts with the server.

---

## Major Iteration 2 — Smarter AI + Explicit State Machine (V3)

### What changed
- Added **difficulty modes**:
  - Random
  - Hunt/Target
- Implemented **hunt/target AI behavior**:
  - Computer fires randomly until it hits a ship
  - After a hit, adjacent cells are queued and targeted
- Introduced an **explicit server-side game state machine**:
  - `SETUP`
  - `PLAYER_TURN`
  - `COMPUTER_TURN`
  - `GAME_OVER`
- AI memory and targeting logic live entirely on the server

### Why this counts as a major iteration
This iteration changes both **game behavior** and **architecture**:
- Computer behavior is no longer purely random
- The server tracks AI intent, not just outcomes
- State transitions are explicit and enforceable
- Client behavior is constrained by server phase

This significantly improves gameplay realism and reinforces server authority over rules and state.

---

## Architecture Snapshot (Required)

### Client Responsibilities
- Render the game UI (grids, scoreboard, history)
- Send player actions via HTTP requests
- Display server-provided state
- Never determine game outcomes locally

### Server Responsibilities
- Random ship placement
- Turn enforcement and sequencing
- Hit/miss validation
- AI decision-making (Random vs Hunt/Target)
- Game-over detection
- State machine management

### Where Game State Lives
- All game state is stored on the **server**
- State is keyed by a session identifier
- The client holds no authoritative state

### State Transitions
- `SETUP → PLAYER_TURN`
- `PLAYER_TURN → COMPUTER_TURN`
- `COMPUTER_TURN → PLAYER_TURN`
- `*_TURN → GAME_OVER`

---

## Known Limitations
- No persistent storage (state resets when the server restarts)
- No player-controlled ship placement
- Single-session gameplay only
- No advanced UI animations

---

## Vibe Coding Reflection
AI tools were used to help scaffold logic, explore design options, and accelerate implementation.  
Final decisions about architecture, state ownership, turn flow, and AI behavior were made intentionally to align with course objectives and ensure server-controlled game logic.

