-- Shareholder registry for a transfer agent (simplified).
DROP TABLE IF EXISTS positions;
DROP TABLE IF EXISTS holders;
DROP TABLE IF EXISTS securities;

CREATE TABLE securities (
    id          SERIAL PRIMARY KEY,
    ticker      TEXT NOT NULL UNIQUE,
    issuer_name TEXT NOT NULL,
    currency    TEXT NOT NULL DEFAULT 'CAD'
);

CREATE TABLE holders (
    id        SERIAL PRIMARY KEY,
    name      TEXT NOT NULL,
    province  TEXT NOT NULL
);

-- Shares a holder owns in a security as of a date.
CREATE TABLE positions (
    holder_id   INTEGER NOT NULL REFERENCES holders(id),
    security_id INTEGER NOT NULL REFERENCES securities(id),
    as_of       DATE    NOT NULL,
    shares      INTEGER NOT NULL CHECK (shares >= 0),
    PRIMARY KEY (holder_id, security_id, as_of)
);

CREATE INDEX positions_security_date ON positions (security_id, as_of);
