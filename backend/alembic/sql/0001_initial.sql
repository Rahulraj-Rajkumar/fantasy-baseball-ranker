CREATE TABLE players (
    id SERIAL PRIMARY KEY,
    mlb_player_id INTEGER NOT NULL UNIQUE,
    name VARCHAR(255) NOT NULL,
    team VARCHAR(8) NOT NULL,
    bats VARCHAR(4),
    throws VARCHAR(4),
    positions VARCHAR(8)[] NOT NULL,
    player_type VARCHAR(16) NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE UNIQUE INDEX ix_players_mlb_player_id ON players (mlb_player_id);
CREATE INDEX ix_players_team ON players (team);
CREATE INDEX ix_players_positions_gin ON players USING GIN (positions);

CREATE TABLE player_stats_wide (
    id SERIAL PRIMARY KEY,
    player_id INTEGER NOT NULL REFERENCES players(id) ON DELETE CASCADE,
    season INTEGER NOT NULL,
    time_window VARCHAR(16) NOT NULL,
    player_type VARCHAR(16) NOT NULL,
    team VARCHAR(8) NOT NULL,
    r NUMERIC(10, 4),
    hr NUMERIC(10, 4),
    rbi NUMERIC(10, 4),
    sb NUMERIC(10, 4),
    avg NUMERIC(10, 4),
    obp NUMERIC(10, 4),
    slg NUMERIC(10, 4),
    ops NUMERIC(10, 4),
    woba NUMERIC(10, 4),
    bb_pct NUMERIC(10, 4),
    k_pct NUMERIC(10, 4),
    pa NUMERIC(10, 2),
    w NUMERIC(10, 4),
    sv NUMERIC(10, 4),
    hld NUMERIC(10, 4),
    qs NUMERIC(10, 4),
    k9 NUMERIC(10, 4),
    bb9 NUMERIC(10, 4),
    era NUMERIC(10, 4),
    whip NUMERIC(10, 4),
    kbb_pct NUMERIC(10, 4),
    gb_pct NUMERIC(10, 4),
    ip NUMERIC(10, 2),
    xwoba NUMERIC(10, 4),
    barrel_pct NUMERIC(10, 4),
    launch_angle_tendency NUMERIC(10, 4),
    source_version VARCHAR(64) NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_player_stats_wide_player_season_window_type
        UNIQUE (player_id, season, time_window, player_type)
);

CREATE INDEX ix_player_stats_wide_season_window_type
    ON player_stats_wide (season, time_window, player_type);
CREATE INDEX ix_player_stats_wide_team ON player_stats_wide (team);
CREATE INDEX ix_player_stats_wide_pa ON player_stats_wide (pa);
CREATE INDEX ix_player_stats_wide_ip ON player_stats_wide (ip);
