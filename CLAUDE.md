# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

A Django learning project: **Coin Forge**, an incremental "clicker" game (UI text is in Spanish). The game — clicking for coins, buying click upgrades, and buying auto-generators — persists per-user state in the database (`clicker.GameState`, one row per `User`), so **you must be logged in to play**. The UI is server-rendered once, then driven by `fetch` POSTs to JSON endpoints.

## Commands

Use the project virtualenv at `.venv`. Prefix commands with `.venv/bin/python` (or activate with `source .venv/bin/activate`).

```bash
.venv/bin/python manage.py runserver        # dev server at http://127.0.0.1:8000/
.venv/bin/python manage.py test             # run all tests
.venv/bin/python manage.py test clicker.tests.ClassName.test_method   # run a single test
.venv/bin/python manage.py check            # system checks
```

The `clicker` app now has a model (`GameState`), so `makemigrations`/`migrate` matter — run them against `db.sqlite3` after touching `clicker/models.py`.

## Architecture

- **`config/`** — Django project package. `settings.py` uses SQLite, `DEBUG=True`, and only Django's contrib apps plus `clicker`. Root URLconf (`config/urls.py`) mounts admin at `admin/` and includes `clicker.urls` at the root.
- **`clicker/`** — the clicker app. `models.py` holds the `GameState` model; the rest of the code is split into two layers: **`services/`** (pure game logic, no Django request/response) and **`views/`** (thin HTTP orchestration). Sibling apps `accounts` (auth) and `bank` (per-user coin vault, tied to `User` via `Company`) live alongside it.

### Layout

```
clicker/
├── views/              # thin HTTP layer; __init__.py re-exports every view so urls.py keeps using views.<name>
│   ├── page_views.py   #   index (initial HTML paint)
│   ├── action_views.py #   click, collect_generators, reset_game
│   └── upgrade_views.py#   buy_click_upgrade, buy_generator
├── services/           # business logic; testable in isolation
│   ├── game_state.py   #   get/save/reset_game_state/serialize (reads GameState by request.user)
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

### Game state lives in the DB, one row per user

State logic is in [clicker/services/game_state.py](clicker/services/game_state.py). Per-user state is a `GameState` row ([clicker/models.py](clicker/models.py), `OneToOneField` to `User`): `get_game_state(request)` does `get_or_create` for `request.user`, `save_game_state(state)` calls `state.save()`, and `reset_game_state(request)` restores the initial field values (from `INITIAL_VALUES`) with the clock restarted. Because state is keyed by user, **every clicker view is `@login_required`** — anonymous visitors are redirected to `accounts:login`. Costs live in [clicker/services/costs.py](clicker/services/costs.py) and scale exponentially — click upgrades `floor(10 * 1.5**level)`, generators `floor(25 * 1.7**count)`.

**Idle production is time-based, not tick-based.** `calculate_offline_production` ([clicker/services/production.py](clicker/services/production.py)) compares `timezone.now()` against the stored `last_collection` `DateTimeField` and credits `elapsed_seconds * generators` coins (it mutates the instance but does **not** save — the view persists). Because of this, **every view that touches state must call `calculate_offline_production(state)` before applying its own change**, otherwise pending idle coins get dropped when `last_collection` is reset. Follow this pattern when adding new endpoints.

`serialize_state` (in `game_state.py`) is the single source of truth for the JSON shape sent to the frontend (it also computes the *next* upgrade/generator costs). Update it, and the corresponding fields in `ui.js`'s `updateInterface`, together.

### Request flow

- `index` renders `templates/clicker/index.html` with the serialized state as template context (initial paint). The template is layout-only and pulls in `partials/stats.html`, `partials/click_button.html`, and `partials/upgrades.html`.
- All mutations are `@login_required @require_POST` JSON endpoints named in [clicker/urls.py](clicker/urls.py) under `app_name = "clicker"`: `click`, `buy_click_upgrade`, `buy_generator`, `collect_generators`, `reset_game`. Purchase endpoints return HTTP 400 with `success: False` when the player can't afford the cost.
- The template exposes reversed URLs to JS via a `urls` object in an inline `<script>`; the JS is split across `static/clicker/js/{api,ui,game}.js` loaded in that order. `api.js` handles CSRF + POSTing, `ui.js` owns the DOM, `game.js` wires button handlers and polls `collect/` every second to sync idle production. CSRF token is pulled from a hidden `#csrf-form` and sent as the `X-CSRFToken` header.
