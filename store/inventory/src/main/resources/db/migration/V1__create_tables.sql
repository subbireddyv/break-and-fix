CREATE TABLE outbox (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    topic       text NOT NULL,
    message_key text NOT NULL,
    payload     text NOT NULL
);

CREATE TABLE stock (
    sku              text PRIMARY KEY,
    available        integer NOT NULL CHECK (available >= 0),
    unit_price_cents bigint NOT NULL CHECK (unit_price_cents > 0)
);

CREATE TABLE reservations (
    order_id uuid PRIMARY KEY,
    sku      text NOT NULL,
    quantity integer NOT NULL CHECK (quantity > 0),
    status   text NOT NULL CHECK (status IN ('RESERVED', 'REJECTED', 'RELEASED'))
);
