CREATE TABLE outbox (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    topic       text NOT NULL,
    message_key text NOT NULL,
    payload     text NOT NULL
);

CREATE TABLE orders (
    id               uuid PRIMARY KEY,
    idempotency_key  text NOT NULL UNIQUE,
    sku              text NOT NULL,
    quantity         integer NOT NULL CHECK (quantity > 0),
    payment_method   text NOT NULL,
    status           text NOT NULL CHECK (status IN ('PENDING', 'CONFIRMED', 'REJECTED')),
    rejection_reason text,
    created_at       timestamptz NOT NULL DEFAULT now()
);
