CREATE TABLE outbox (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    topic       text NOT NULL,
    message_key text NOT NULL,
    payload     text NOT NULL
);

CREATE TABLE payments (
    order_id     uuid PRIMARY KEY,
    amount_cents bigint NOT NULL CHECK (amount_cents > 0),
    status       text NOT NULL CHECK (status IN ('APPROVED', 'DECLINED')),
    created_at   timestamptz NOT NULL DEFAULT now()
);
