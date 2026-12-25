#!/bin/sh
set -eu

# Each service gets its own login and owns only its own schema.
create_schema() {
  psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
    -v service="$1" -v password="$2" <<'SQL'
CREATE ROLE :"service" LOGIN PASSWORD :'password';
CREATE SCHEMA :"service" AUTHORIZATION :"service";
SQL
}

create_schema orders "$ORDERS_DB_PASSWORD"
create_schema inventory "$INVENTORY_DB_PASSWORD"
create_schema payments "$PAYMENTS_DB_PASSWORD"
