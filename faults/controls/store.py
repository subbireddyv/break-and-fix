"""Connections to the store."""

import os
import urllib.request

import psycopg

SERVICES = ("orders", "inventory", "payments")


def connect(service, **options):
    return psycopg.connect(
        host="postgres",
        dbname="store",
        user=service,
        password=os.environ[f"{service.upper()}_DB_PASSWORD"],
        connect_timeout=3,
        **options,
    )


def http(method, url, body=None, headers=None):
    request = urllib.request.Request(
        url, method=method, data=body, headers={"Content-Type": "application/json", **(headers or {})}
    )
    with urllib.request.urlopen(request, timeout=5) as response:
        return response.read().decode()
