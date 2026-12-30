-- Home Stakes schema. Created idempotently on startup.

CREATE TABLE IF NOT EXISTS player (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL COLLATE NOCASE UNIQUE,
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS game (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    label TEXT NOT NULL,
    location TEXT NOT NULL DEFAULT '',
    small_blind_cents INTEGER NOT NULL DEFAULT 0
        CHECK (small_blind_cents >= 0),
    big_blind_cents INTEGER NOT NULL DEFAULT 0
        CHECK (big_blind_cents >= 0),
    default_buy_in_cents INTEGER NOT NULL DEFAULT 0
        CHECK (default_buy_in_cents >= 0),
    status TEXT NOT NULL DEFAULT 'live'
        CHECK (status IN ('live', 'closed')),
    voided INTEGER NOT NULL DEFAULT 0
        CHECK (voided IN (0, 1)),
    void_reason TEXT NOT NULL DEFAULT '',
    started_at TEXT NOT NULL,
    ended_at TEXT
);

CREATE TABLE IF NOT EXISTS game_player (
    game_id INTEGER NOT NULL REFERENCES game (id) ON DELETE CASCADE,
    player_id INTEGER NOT NULL REFERENCES player (id) ON DELETE RESTRICT,
    seat INTEGER,
    PRIMARY KEY (game_id, player_id)
);

CREATE TABLE IF NOT EXISTS txn (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    game_id INTEGER NOT NULL REFERENCES game (id) ON DELETE CASCADE,
    player_id INTEGER NOT NULL REFERENCES player (id) ON DELETE RESTRICT,
    kind TEXT NOT NULL
        CHECK (kind IN ('buy_in', 'cash_out', 'adjustment')),
    amount_cents INTEGER NOT NULL,
    note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    CHECK (
        (kind = 'buy_in' AND amount_cents > 0)
        OR (kind = 'cash_out' AND amount_cents >= 0)
        OR (kind = 'adjustment' AND amount_cents != 0)
    )
);

CREATE INDEX IF NOT EXISTS idx_txn_game ON txn (game_id);
CREATE INDEX IF NOT EXISTS idx_txn_player ON txn (player_id);
