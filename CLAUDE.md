# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

A Django learning project: **Coin Forge**, an incremental "clicker" game (UI text is in Spanish). The entire game — clicking for coins, buying click upgrades, and buying auto-generators — runs off Django's session; there are **no database models** for game state. The UI is server-rendered once, then driven by `fetch` POSTs to JSON endpoints.

## Commands

Use the project virtualenv at `.venv`. Prefix commands with `.venv/bin/python` (or activate with `source .venv/bin/activate`).

```bash
.venv/bin/python manage.py runserver        # dev server at http://127.0.0.1:8000/
.venv/bin/python manage.py test             # run all tests
.venv/bin/python manage.py test clicker.tests.ClassName.test_method   # run a single test
.venv/bin/python manage.py check            # system checks
```

Migration commands are effectively no-ops today (no app models), but `makemigrations`/`migrate` still apply for Django's built-in apps against `db.sqlite3`.

## Architecture

- **`config/`** — Django project package. `settings.py` uses SQLite, `DEBUG=True`, and only Django's contrib apps plus `clicker`. Root URLconf (`config/urls.py`) mounts admin at `admin/` and includes `clicker.urls` at the root.
- **`clicker/`** — the single app. `models.py`, `admin.py`, and `tests.py` are all empty scaffolding. The code is split into two layers: **`services/`** (pure game logic, no Django request/response) and **`views/`** (thin HTTP orchestration).

### Layout

```
clicker/
├── views/              # thin HTTP layer; __init__.py re-exports every view so urls.py keeps using views.<name>
│   ├── page_views.py   #   index (initial HTML paint)
│   ├── action_views.py #   click, collect_generators, reset_game
│   └── upgrade_views.py#   buy_click_upgrade, buy_generator
├── services/           # business logic; testable in isolation
│   ├── game_state.py   #   SESSION_KEY, INITIAL_STATE, get/save/create_initial/serialize
│   ├── production.py   #   calculate_offline_production
│   └── costs.py        #   get_click_upgrade_cost, get_generator_cost (pure, no Django import)
├── templates/clicker/
│   ├── index.html      # layout only; {% include %}s the partials
│   └── partials/       #   stats.html, click_button.html, upgrades.html
├── static/clicker/
│   ├── css/style.css
│   └── js/             # loaded in order api → ui → game (classic scripts, shared global scope)
│       ├── api.js      #   csrfToken + postRequest
│       ├── ui.js       #   DOM refs + updateInterface / showMessage / createFloatingCoin
│       └── game.js     #   button wiring + 1s collect polling
└── urls.py
```

### Game state lives in the session, not the DB

State logic is in [clicker/services/game_state.py](clicker/services/game_state.py). There is one `INITIAL_STATE` dict; per-visitor state is read from and written back to `request.session["clicker_state"]` (the `SESSION_KEY` constant) via `get_game_state` / `save_game_state`, and `create_initial_state()` builds a fresh copy with the clock started (used by both first-visit and `reset_game`). Costs live in [clicker/services/costs.py](clicker/services/costs.py) and scale exponentially — click upgrades `floor(10 * 1.5**level)`, generators `floor(25 * 1.7**count)`.

**Idle production is time-based, not tick-based.** `calculate_offline_production` ([clicker/services/production.py](clicker/services/production.py)) compares `time.time()` against the stored `last_collection` timestamp and credits `elapsed_seconds * generators` coins. Because of this, **every view that touches state must call `calculate_offline_production(state)` before applying its own change**, otherwise pending idle coins get dropped when `last_collection` is reset. Follow this pattern when adding new endpoints.

`serialize_state` (in `game_state.py`) is the single source of truth for the JSON shape sent to the frontend (it also computes the *next* upgrade/generator costs). Update it, and the corresponding fields in `ui.js`'s `updateInterface`, together.

### Request flow

- `index` renders `templates/clicker/index.html` with the serialized state as template context (initial paint). The template is layout-only and pulls in `partials/stats.html`, `partials/click_button.html`, and `partials/upgrades.html`.
- All mutations are `@require_POST` JSON endpoints named in [clicker/urls.py](clicker/urls.py) under `app_name = "clicker"`: `click`, `buy_click_upgrade`, `buy_generator`, `collect_generators`, `reset_game`. Purchase endpoints return HTTP 400 with `success: False` when the player can't afford the cost.
- The template exposes reversed URLs to JS via a `urls` object in an inline `<script>`; the JS is split across `static/clicker/js/{api,ui,game}.js` loaded in that order. `api.js` handles CSRF + POSTing, `ui.js` owns the DOM, `game.js` wires button handlers and polls `collect/` every second to sync idle production. CSRF token is pulled from a hidden `#csrf-form` and sent as the `X-CSRFToken` header.
