"""The web server of the game. It serves the page and a small API, only to this computer."""

import secrets
import threading
from typing import Literal

from fastapi import Cookie, FastAPI, HTTPException, Request, Response
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from game.engine import Game, NotNow
from game.parts import Agent, Controls, Fixes
from game.storage import Storage

PAGE = "/app/page"
HOSTS = ("localhost:8080", "127.0.0.1:8080")
COOKIE = "player"
HEADERS = {
    "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
}


class Start(BaseModel):
    kind: Literal["visitor", "test", "main", "main-test"]
    wait: Literal["quick", "full"] = "full"


class Purchase(BaseModel):
    sku: Literal["keyboard", "mouse", "monitor"]


class Answer(BaseModel):
    cause: str
    service: str
    fix: str


class Fix(BaseModel):
    attempt: int
    fix: str


def create_app(game, page=PAGE):
    app = FastAPI(openapi_url=None)

    # Added before the compression, so that it also sees refused requests.
    app.add_middleware(GZipMiddleware, minimum_size=1000)

    @app.middleware("http")
    async def protect(request: Request, call_next):
        # Another website that is open in the same browser must not be able to play or to approve a fix.
        host = request.headers.get("host")
        if host not in HOSTS or (request.method != "GET" and request.headers.get("origin") != f"http://{host}"):
            return JSONResponse({"detail": "Not allowed."}, 403)
        response = await call_next(request)
        response.headers.update(HEADERS)
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(NotNow)
    def not_now(request, error):
        return JSONResponse({"detail": "That is not possible at this moment."}, 409)

    @app.get("/api/state")
    def state(response: Response, player: str | None = Cookie(None)):
        if player is None:
            # Random, and forgotten when the browser closes. It only tells whose round it is and is never saved.
            player = secrets.token_urlsafe(16)
            response.set_cookie(COOKIE, player, httponly=True, samesite="strict")
        return game.state(player)

    @app.get("/api/choices")
    def choices():
        return game.choices()

    @app.get("/api/evidence")
    def evidence(player: str = Cookie()):
        # Sent as it is, because checking every value of it again would take longer than collecting it.
        return JSONResponse(game.evidence(player))

    @app.post("/api/start")
    def start(body: Start, player: str = Cookie()):
        game.start(player, body.kind, body.wait)
        return game.state(player)

    @app.post("/api/answer")
    def answer(body: Answer, player: str = Cookie()):
        game.answer(player, body.model_dump())
        return game.state(player)

    @app.post("/api/fix")
    def fix(body: Fix, player: str = Cookie()):
        game.approve_fix(player, body.attempt, body.fix)
        return game.state(player)

    @app.post("/api/decline")
    def decline(player: str = Cookie()):
        game.decline(player)
        return game.state(player)

    @app.post("/api/buy")
    def buy(body: Purchase, player: str = Cookie()):
        game.buy(player, body.sku)
        return game.state(player)

    @app.post("/api/follow")
    def follow(player: str = Cookie()):
        game.follow(player)
        return game.state(player)

    @app.post("/api/leave")
    def leave(player: str = Cookie()):
        game.leave(player)
        return game.state(player)

    @app.get("/api/{path:path}")
    def unknown(path: str):
        raise HTTPException(404)

    app.mount("/", StaticFiles(directory=page, html=True, check_dir=False))
    return app


def app(choose=secrets.choice):
    game = Game(Controls(), Agent(), Fixes(), Storage("/results", "/state"), choose=choose)
    threading.Thread(target=game.run, daemon=True).start()
    return create_app(game)
