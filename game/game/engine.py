"""Runs the game. Requests of the page only note what the visitor wants. All work happens in tick(), in one thread."""

import secrets
import threading
import time
from datetime import UTC, datetime

from game import main_round, plain
from game import round as rounds
from game.failures import FAILURES
from game.round import BROKEN, COLLECTING, FINISHED, GETTING_READY, INVESTIGATING, REPAIRING, Round

# Normal orders before the store breaks, and how much the agent sees. It starts 45 seconds after the store breaks, so the
# round before is always at least 45 seconds further away than it can see. Its metrics look back another 30 seconds.
NORMAL_SECONDS = {"quick": 75, "full": 240}
SECONDS_THE_AGENT_SEES = {"quick": 75, "full": 240}
SECONDS_BROKEN_BEFORE_RUN = 45
# The same for every failure, so that the waiting time says nothing. Traces need some seconds to become searchable.
SECONDS_TO_COLLECT = 55
SECONDS_TO_EVIDENCE = 60
MAX_SECONDS_TO_COLLECT = 90
MAX_SECONDS_TO_GET_READY = 15 * 60
MAX_SECONDS_TO_ANSWER = 15 * 60
# The agent stops after 120 seconds. A run that takes longer has crashed.
MAX_AGENT_SECONDS = 150
# Browsers slow down hidden tabs to about one request per minute.
SECONDS_WITHOUT_CONTACT = 3 * 60
SECONDS_TO_CHECK_A_FIX = 30
SECONDS_BETWEEN_CHECKS = 5
GOOD_CHECKS_NEEDED = 2
SECONDS_TO_WATCH_AFTER_THE_END = 90
SECONDS_BETWEEN_ORDER_STARTS = 20 * 60
# How long a main round waits for its order after the repair, before it shows the end anyway.
SECONDS_FOR_THE_LAST_ORDER = 30


class NotNow(Exception):
    """The visitor asked for something that is not possible in this step."""


class Game:
    def __init__(self, controls, agent, fixes, storage, clock=time.time, choose=secrets.choice):
        self._controls, self._agent, self._fixes, self._storage = controls, agent, fixes, storage
        self._clock, self._choose = clock, choose
        self._lock = threading.RLock()
        self._round = None
        self._ended = []
        self._choices = None
        self._status = {}
        self._next_check = self._next_status = self._next_look = 0
        self._last_page_contact = self._last_player_contact = None
        self._orders_started_at = storage.orders_started_at()
        if self._orders_started_at:
            # The page may still be open after a crash, so it gets the usual time to come back.
            self._last_page_contact = clock()
        self._notice = None
        # The shop: what the store shows now, the order that is followed, and what a visitor wants to buy.
        self._store = self._order = self._wanted = None
        self._unfinished = storage.unfinished()
        if self._unfinished:
            self._notice = "The last round was interrupted. The store is being repaired."

    # What the page asks for

    def state(self, player):
        with self._lock:
            now = self._clock()
            self._last_page_contact = now
            round = self._round
            common = {"model": (self._choices or {}).get("model"), "ready": self._choices is not None, "notice": self._notice}
            if round and round.player == player:
                self._last_player_contact = now
                if round.is_main:
                    return {**common, **main_round.view(round, now, NORMAL_SECONDS[round.wait], SECONDS_BROKEN_BEFORE_RUN,
                                                        self._store, self._order_of(player))}
                return {**common, **rounds.view(round, now, NORMAL_SECONDS[round.wait], SECONDS_TO_EVIDENCE)}
            if round and round.phase != FINISHED:
                return {**common, "step": "busy"}
            return {**common, "step": "start", "normal_seconds": int(self._status.get("normal_seconds", 0)),
                    "normal_seconds_needed": NORMAL_SECONDS, "now": now, "store": self._store, "order": self._order_of(player)}

    def _order_of(self, player):
        """Without the name of the player, which is a secret of their browser."""
        order = self._order
        return {name: value for name, value in order.items() if name != "player"} if order and order["player"] == player else None

    def choices(self):
        if self._choices is None:
            raise NotNow
        return self._choices

    def evidence(self, player):
        with self._lock:
            round = self._own_round(player, INVESTIGATING, REPAIRING, FINISHED)
            if round.evidence is None:
                raise NotNow
            # The clock of the visitor starts when the evidence is handed over for the first time.
            round.evidence_shown_at = round.evidence_shown_at or self._clock()
            return round.evidence

    def start(self, player, kind, wait="full"):
        with self._lock:
            if self._choices is None or (self._round and self._round.phase != FINISHED):
                raise NotNow
            now = self._clock()
            name = datetime.fromtimestamp(now, UTC).strftime("%Y%m%d-%H%M%S")
            self._round = Round(name, player, kind, self._choose(sorted(FAILURES)), now, wait)
            if not self._round.is_main:
                # Nothing of the shop or of a main round may be seen while somebody looks for the cause.
                self._store = self._order = self._wanted = None
            self._last_player_contact = now
            self._notice = None

    def answer(self, player, answer):
        with self._lock:
            round = self._own_round(player, INVESTIGATING)
            if round.answer is not None or round.evidence_shown_at is None:
                raise NotNow
            round.answer = self._checked(answer)
            round.answered_at = self._clock()

    def approve_fix(self, player, attempt, fix):
        with self._lock:
            round = self._own_round(player, REPAIRING)
            # A second click repeats the number of the first one.
            if not round.can_try_a_fix() or attempt != len(round.fixes) + 1 or fix not in self._choices["fixes"]:
                raise NotNow
            round.wanted_fix = fix

    def decline(self, player):
        with self._lock:
            round = self._own_round(player, REPAIRING)
            if not round.is_main or round.declined or round.fixes or round.wanted_fix:
                raise NotNow
            round.declined = True

    def leave(self, player):
        with self._lock:
            self._own_round(player, GETTING_READY, BROKEN, COLLECTING, INVESTIGATING, REPAIRING, FINISHED).leave = True

    def buy(self, player, sku):
        with self._lock:
            round, order = self._round, self._order_of(player)
            running = round is not None and round.phase != FINISHED
            if running and not (round.is_main and round.player == player and round.phase in (GETTING_READY, BROKEN, COLLECTING)):
                raise NotNow
            if self._wanted or (order and order["status"] == "PENDING"):
                raise NotNow
            self._wanted = {"player": player, "sku": sku}
            self._notice = None

    def follow(self, player):
        """The visitor does not want to buy again and looks at another order instead."""
        with self._lock:
            round = self._own_round(player, BROKEN)
            if not round.is_main:
                raise NotNow
            round.follows = True

    def _own_round(self, player, *phases):
        if self._round is None or self._round.player != player or self._round.phase not in phases:
            raise NotNow
        return self._round

    def _checked(self, answer):
        lists = self._choices
        cause, service, fix = answer["cause"], answer["service"], answer["fix"]
        not_sure, no_fix = lists["not_sure"], lists["no_fix"]
        if cause not in (*lists["causes"], not_sure) or service not in lists["services"] or fix not in (*lists["fixes"], no_fix):
            raise NotNow
        # The same rules as for the agent: without a known problem there is nothing to fix.
        if cause == not_sure:
            return {"cause": cause, "service": not_sure, "fix": no_fix}
        if cause == lists["no_problem"]:
            return {"cause": cause, "service": lists["no_service"], "fix": no_fix}
        return {"cause": cause, "service": service, "fix": fix}

    # The work

    def run(self):
        while True:
            self.tick()
            time.sleep(0.5)

    def tick(self):
        for work in (self._clean_up, self._load_choices, self._keep_orders_flowing, self._drop_lost_round, self._play, self._buy,
                     self._look_at_the_store):
            try:
                work()
            except Exception as error:
                # Only the type. The text could name the failure.
                print(f"{work.__name__.strip('_')}: {type(error).__name__}", flush=True)

    def _load_choices(self):
        if self._choices is None:
            choices = self._agent.choices()
            self._choices = {**choices, "fix_effects": self._fixes.descriptions(), "seconds_to_answer": rounds.SECONDS_TO_ANSWER,
                             "plain_causes": plain.CAUSES, "plain_fixes": plain.FIXES}

    def _keep_orders_flowing(self):
        now = self._clock()
        active = self._round is not None and self._round.phase != FINISHED
        used = active or (self._last_page_contact is not None and now - self._last_page_contact < SECONDS_WITHOUT_CONTACT)
        if used and not active and now >= self._next_status:
            self._next_status = now + 1
            self._status = self._controls.status()
            started = self._orders_started_at
            # The flow stops by itself after an hour, so it is started again while somebody uses the page.
            if self._status["orders"] == "stopped" or (started and now - started > SECONDS_BETWEEN_ORDER_STARTS):
                self._start_orders(now)
        elif not used and self._orders_started_at:
            self._controls.stop_orders()
            self._storage.save_orders_started_at(None)
            self._orders_started_at = None
            self._status = {}
            self._store = None

    def _shop_is_open(self):
        round = self._round
        return self._orders_started_at is not None and (round is None or round.phase == FINISHED or round.is_main)

    def _buy(self):
        wanted = self._wanted
        if wanted is None:
            return
        try:
            order = self._controls.buy(wanted["sku"]) if self._shop_is_open() else None
        finally:
            self._wanted = None
        with self._lock:
            if order is None:
                self._notice = "The shop takes only a few orders from this page. Please wait some minutes before you buy again."
            else:
                self._order = {**order, "player": wanted["player"], "own": True, "status": "PENDING", "stop": "inventory", "ahead": 0}
                self._next_look = 0

    def _look_at_the_store(self):
        now = self._clock()
        if not self._shop_is_open() or now < self._next_look:
            return
        self._next_look = now + 1
        round = self._round
        broken_main = round is not None and round.is_main and round.phase in (BROKEN, COLLECTING, INVESTIGATING)
        if broken_main:
            self._follow_an_order(round, now)
        seen = self._controls.show(self._order["id"] if self._order else "")
        with self._lock:
            chosen = seen.pop("chosen")
            self._store = seen
            if chosen and self._order:
                self._order.update(status=chosen["status"], stop=chosen["stop"], ahead=chosen["ahead"])
                if chosen["status"] != "PENDING":
                    self._order["seen"].setdefault("finished", round_seconds(now - self._order["placed_at"]))
            if round is not None and round.is_main:
                round.order = self._order_of(round.player)
                if round.phase != FINISHED or now - round.finished_at < SECONDS_TO_WATCH_AFTER_THE_END:
                    round.history.append([round_seconds(now), sum(seen["waiting"].values())])

    def _follow_an_order(self, round, now):
        if self._order and self._order["player"] == round.player and self._order["placed_at"] >= round.broke_at:
            return
        if self._wanted is None and (round.follows or now >= round.broke_at + SECONDS_BROKEN_BEFORE_RUN):
            order = self._controls.follow(round.broke_at)
            if order:
                self._order = {**order, "player": round.player, "own": False, "status": "PENDING", "stop": "inventory", "ahead": 0}

    def _start_orders(self, now):
        self._storage.save_orders_started_at(now)
        self._controls.start_orders()
        self._orders_started_at = now

    def _drop_lost_round(self):
        round = self._round
        if round is None or self._clock() - self._last_player_contact < SECONDS_WITHOUT_CONTACT:
            return
        if round.phase != FINISHED:
            self._end(round, "abandoned")
        self._round = None

    def _play(self):
        round = self._round
        if round is None:
            return
        if round.leave and round.phase in (GETTING_READY, BROKEN, COLLECTING, INVESTIGATING):
            self._end(round, "stopped")
            self._round = self._order = None
            return
        if round.leave and round.phase == FINISHED:
            self._round = self._order = None
            return
        step = {
            GETTING_READY: self._get_ready,
            BROKEN: self._start_the_agent,
            COLLECTING: self._collect_evidence,
            INVESTIGATING: self._wait_for_answers,
            REPAIRING: self._repair,
            FINISHED: self._watch_the_end,
        }[round.phase]
        try:
            step(round, self._clock())
        except Exception:
            if round.phase == BROKEN or (round.phase == COLLECTING and self._too_late_to_collect(round)):
                self._give_up(round)
            raise

    def _too_late_to_collect(self, round):
        return self._clock() > round.broke_at + MAX_SECONDS_TO_COLLECT

    def _give_up(self, round):
        self._end(round, "failed")
        self._round = None
        self._notice = "Something went wrong, so the round was stopped. Please start again."

    def _get_ready(self, round, now):
        if now - round.asked_at > MAX_SECONDS_TO_GET_READY:
            self._give_up(round)
            return
        if self._ended or self._unfinished:
            return
        status = self._controls.status()
        round.normal_seconds = status["normal_seconds"]
        if status["orders"] == "stopped":
            self._start_orders(now)
        if status["failure"] is not None or status["normal_seconds"] < NORMAL_SECONDS[round.wait]:
            return
        round.choices = self._choices
        round.broke_at = now
        # Saved first, so that a crash at any point still leads to a reset.
        self._storage.save_unfinished(rounds.record(round))
        try:
            started = self._controls.start(round.failure)
        except Exception:
            self._give_up(round)
            raise
        if started:
            round.phase = BROKEN
        else:
            round.broke_at = None
            self._storage.forget_unfinished()

    def _start_the_agent(self, round, now):
        if now >= round.broke_at + SECONDS_BROKEN_BEFORE_RUN:
            round.run_id = self._agent.start_run(SECONDS_THE_AGENT_SEES[round.wait])
            round.run_started_at = now
            round.phase = COLLECTING

    def _collect_evidence(self, round, now):
        if round.is_main:
            # The page shows each step of the agent as soon as it is done.
            round.run = self._agent.run(round.run_id)
        if round.evidence is None and now >= round.broke_at + SECONDS_TO_COLLECT:
            round.evidence = self._agent.evidence(round.run_id)
        if round.evidence and self._clock() >= round.broke_at + SECONDS_TO_EVIDENCE:
            self._storage.save_unfinished(rounds.record(round))
            round.phase = INVESTIGATING

    def _wait_for_answers(self, round, now):
        if round.answer is None and not round.is_main:
            if now > round.broke_at + SECONDS_TO_EVIDENCE + MAX_SECONDS_TO_ANSWER:
                self._end(round, "no-answer")
                self._round = None
                self._notice = "The round ended because there was no answer."
            return
        if not self._agent_is_done(round, now):
            return
        status = self._controls.status()
        with self._lock:
            round.failure_seconds_left = status["seconds_left"] or 0
            if status["failure"] is None:
                round.ended_by_time_limit = True
                self._finish(round)
            else:
                self._storage.save_unfinished(rounds.record(round))
                round.phase = REPAIRING

    def _agent_is_done(self, round, now):
        round.run = self._agent.run(round.run_id)
        return round.run["status"] == "finished" or now - round.run_started_at > MAX_AGENT_SECONDS

    def _repair(self, round, now):
        if round.wanted_fix:
            self._run_wanted_fix(round)
            return
        if round.leave:
            self._finish(round)
            return
        if now < self._next_check:
            return
        self._next_check = now + SECONDS_BETWEEN_CHECKS
        round.live = self._agent.live(round.run_started_at)
        status = self._controls.status()
        round.failure_seconds_left = status["seconds_left"] or 0
        self._judge_last_fix(round, now, failure_is_active=status["failure"] is not None)
        if status["failure"] is None:
            # Its own time limit ended the failure, so a recovery from now on proves nothing about a fix.
            round.ended_by_time_limit = round.repaired_by is None
            self._finish(round)
        elif round.is_main and round.repaired_by and self._last_order_is_done(round, now):
            self._finish(round)

    @staticmethod
    def _last_order_is_done(round, now):
        waits = round.order is not None and round.order["status"] == "PENDING"
        return not waits or now - round.repaired_at > SECONDS_FOR_THE_LAST_ORDER

    def _run_wanted_fix(self, round):
        fix = {"fix": round.wanted_fix, "attempt": len(round.fixes) + 1, "approved_at": self._clock(), "result": "checking"}
        try:
            outcome = self._fixes.run(round.run_id, fix["attempt"], fix["fix"])
            fix.update(worked=outcome["worked"], detail=outcome["detail"] if outcome["worked"] else "The fix could not be completed.")
        except Exception as error:
            fix.update(worked=False, detail="The fix could not be completed.")
            print(f"run_wanted_fix: {type(error).__name__}", flush=True)
        with self._lock:
            round.fixes.append({**fix, "finished_at": self._clock()})
            round.good_checks = 0
            round.wanted_fix = None
        self._storage.save_unfinished(rounds.record(round))
        self._next_check = 0

    def _judge_last_fix(self, round, now, failure_is_active):
        if not round.fixes or round.repaired_by or not failure_is_active:
            return
        last = round.fixes[-1]
        round.good_checks = round.good_checks + 1 if round.live["problems"] == [] else 0
        if round.good_checks >= GOOD_CHECKS_NEEDED:
            # A slow recovery can belong to the right fix although another one was tried after it.
            helped = next((fix for fix in round.fixes if fix["fix"] == round.truth["fix"]), last)
            if last is not helped:
                last["result"] = "not-recovered"
            helped.update(result="recovered", seconds=round_seconds(now - helped["finished_at"]))
            round.repaired_by, round.repaired_at = helped["fix"], now
        elif now - last["finished_at"] >= SECONDS_TO_CHECK_A_FIX:
            last["result"] = "not-recovered"

    def _finish(self, round):
        round.finished_at = self._clock()
        round.leave = False
        self._next_check = 0
        self._end(round, "played")
        round.phase = FINISHED

    def _watch_the_end(self, round, now):
        """The reset has started, so the charts now show the store on its way back to normal."""
        if now >= self._next_check and now - round.finished_at < SECONDS_TO_WATCH_AFTER_THE_END:
            self._next_check = now + SECONDS_BETWEEN_CHECKS
            round.live = self._agent.live(round.run_started_at)

    # The end of a round

    def _end(self, round, outcome):
        round.outcome = outcome
        if round.broke_at is not None:
            self._ended.append(round)
            self._storage.save_unfinished(rounds.record(round))

    def _clean_up(self):
        """Resets the store first and saves second, again and again until both have worked."""
        if self._unfinished:
            self._controls.reset()
            self._storage.save_result({**self._unfinished, "outcome": self._unfinished["outcome"] or "interrupted"})
            self._storage.forget_unfinished()
            self._unfinished = None
            self._notice = "The last round was interrupted. The store was repaired."
        for round in list(self._ended):
            if not getattr(round, "was_reset", False):
                self._controls.reset()
                round.was_reset = True
            now = self._clock()
            if round.run_id and not self._agent_is_done(round, now):
                continue
            if round is self._round and now - round.finished_at < SECONDS_TO_WATCH_AFTER_THE_END:
                # Waits, so that the saved charts show the recovery to its end.
                continue
            self._storage.save_result(rounds.record(round))
            self._storage.forget_unfinished()
            self._ended.remove(round)


def round_seconds(seconds):
    return int(seconds + 0.5)
