"""A request's life in the game: the prompt hook (`heard`) and `bridge status`.
"""

import json
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

from . import stats
from .common import ENV, connect
from .geometry import facing_from_yaw, origin_in_front
from .rcon import Rcon, RconError
from .status import REQUEST_KEPT, THINKING, Status, agent_id, clean, in_background, locked, run_ticker
from .where import look_target, marker_spot, on_the_ground, placement, player_view, resolve_player

TICKER = Path("out/ticker.pid")


def start_ticker() -> None:
    """Start the background process that keeps the request bars moving, unless
    one is already running. It ends by itself when the request closes."""
    try:
        os.kill(int(TICKER.read_text()), 0)
        return  # still alive
    except (OSError, ValueError):
        pass
    sys.stdout.flush()
    if not in_background():
        return
    try:
        TICKER.write_text(str(os.getpid()))
        with connect() as rcon:
            run_ticker(rcon)
    finally:
        TICKER.unlink(missing_ok=True)
        os._exit(0)


# Prompts about the project, not the game: these are not shown in the game.
DEV_WORDS = re.compile(
    r"\b(commit\w*|push(?:ed)?|merged?|branch(?:es)?|pull request|pr|git|github|gitignore|tests?|pytest|lint|code|refactor|"
    r"readme|docs?|documentation|claude\.md|memory|artifact|report|reports|stats|tokens?|"
    r"benchmark|logs?|python|script|plugin|install|docker|config|settings|hooks?|feature|"
    r"function|bug|error|agents?|effort|model|deploy|release|repo|repository)\b", re.IGNORECASE)


# ...unless they also say where in the game something should happen
GAME_PLACES = re.compile(
    r"in front of me|where i'?m looking|next to me|behind me|around me|on top of|take me|"
    r"teleport|\btp\b|give me|my left|my right|over there", re.IGNORECASE)


# A question asks about something; it does nothing in the game ("why is there a beacon?",
# "main has the fix?"). A polite request is still a request ("can you make it night?").
QUESTION = re.compile(r"^(why|what|how|when|where|which|who|whose|does|do|did|is|are|was|were|has|have|"
                      r"had|should|shall|isn'?t|aren'?t|doesn'?t)\b|\?\s*$", re.IGNORECASE)
ASKING = re.compile(r"^(can|could|would|will) you\b|^please\b", re.IGNORECASE)


def is_game_request(prompt: str) -> bool:
    """Whether a prompt is for the game (shown on the status bar at once) or
    about the project (commits, docs, reports, questions: not shown). Everything said
    on the phone page is for the game. A game request missed here is still shown,
    a moment later, when its build calls `status start`."""
    if os.environ.get("CRAFT_REPLY_ID") or GAME_PLACES.search(prompt):
        return True
    if DEV_WORDS.search(prompt):
        return False
    return bool(ASKING.search(prompt)) or not QUESTION.search(prompt)


def cmd_heard() -> None:
    """Called by the prompt hook the moment a request arrives: show it in the
    game at once, before any thinking. Reads the hook's JSON from stdin, says
    nothing, and never fails (no server or nobody online is fine)."""
    from . import cadence
    arrived = time.time()  # the clock every result of this request is shown on
    try:
        prompt = " ".join(str(json.load(sys.stdin).get("prompt", "")).split())
    except ValueError:
        return
    if not prompt or prompt.startswith(("/", "<", "[")):
        return  # a command, or a note from an agent or the system: not a request
    cadence.mark_arrival(arrived)
    from . import fast
    only = os.environ.get("CRAFT_LANGUAGE", "").lower()
    if only and is_game_request(prompt):  # learning a language: the model judges each game request
        name = only.capitalize()
        print(f"{name}-only mode, for learning {name}. Do a request only if it is in {name}. If it is not, "
              f"do nothing in the game: reply with how to say it in {name}. After doing a {name} request, "
              f"reply in {name} with the English in brackets, and if the {name} had a mistake, give the "
              "right way to say it, kindly.")
    elif not only and fast.match(prompt):  # a known phrase: do it now, before the model has read it
        began = time.time()
        try:
            with connect() as rcon:
                done = fast.run(rcon, resolve_player(rcon, None, ENV), prompt, look_target, player_view,
                                t0=arrived)
        except (RconError, OSError) as e:
            done = None
            stats.log_event("fast", prompt=prompt[:500], error=str(e)[:200])
        if done:
            stats.log_event("fast", prompt=prompt[:500], done=done, seconds=round(time.time() - began, 2))
            if fast.blocks_model():  # done: no model needed, so none is asked
                fast.remember_untold(prompt, done)  # told to the model with its next prompt
                print(json.dumps({"decision": "block", "reason": "Done in the game: " + "; ".join(done) + "."}))
                return
            print("Already done in the game by the fast path (do not do it again): " + "; ".join(done)
                  + ". Reply in one short sentence that it is done.")
            return
    if untold := fast.take_untold():  # what the fast path did while the model was not asked
        print("Since your last turn, the fast path did these in the game, without you (they are "
              "in `bridge list` and can be undone): " + " | ".join(untold))
    if not is_game_request(prompt):
        stats.log_event("heard", prompt=prompt[:500], shown=False, game=False, words=len(prompt.split()), chars_collapsed=len(prompt))
        return  # about the project, not the game: nothing to show in it
    shown_in_game = False
    try:
        with connect() as rcon:
            player = resolve_player(rcon, None, ENV)  # only if someone is there to see it
            with locked():
                status = Status.attach(rcon)
                if status and status.helpers:
                    return  # a build is under way: its bars stay as they are
                if status:
                    status.rename(prompt)
                else:
                    from .status import clear_alerts
                    clear_alerts(rcon)  # an earlier failure's "!" goes when a new request comes
                    status = Status(rcon, prompt, (0, 0, 0))
                    status.start(place_marker=False)
                    # Up at once over the crosshair (or ahead, at the sky) so the player sees
                    # something is happening; it moves to the build's site once that is known.
                    pos, yaw, pitch = player_view(rcon, player)
                    target = look_target(rcon, pos, yaw, pitch)
                    if target:
                        status.move(marker_spot(rcon, target[1]))
                    else:
                        _, forward = facing_from_yaw(yaw)
                        x, y, z = origin_in_front(pos, forward, 4)
                        status.move((x, y + 2, z))
                status.player = player  # the action bar and the finish go to whoever asked
                status.asked = prompt
                status.agent("claude", THINKING)
                status.save()
                shown_in_game = True
        start_ticker()
    except (RconError, OSError):
        pass
    finally:
        stats.log_event("heard", prompt=prompt[:500], shown=shown_in_game, words=len(prompt.split()), chars_collapsed=len(prompt))


LOOKING = ("list", "tps", "data get", "bossbar", "title", "tellraw", "execute as", "forceload query")


def changed_in_game_since(t0: float | None) -> bool:
    """Whether anything reached the game after t0: a command that changes it, placed blocks,
    or a fast phrase done (looking, the status bar and messages do not count)."""
    if t0 is None:
        return True  # no clock to judge by: do not call it a failure
    try:
        lines = stats.EVENTS.read_text().splitlines()[-400:]
    except OSError:
        return True
    for line in reversed(lines):
        try:
            e = json.loads(line)
            t = datetime.fromisoformat(e["ts"].replace("Z", "+00:00")).timestamp()
        except (ValueError, KeyError):
            continue
        if t < t0:
            break
        if e.get("kind") == "blocks" or (e.get("kind") == "fast" and e.get("done")):
            return True
        if e.get("kind") == "cmd" and not str(e.get("command", "")).startswith(LOOKING):
            return True
    return False


def last_reply() -> str:
    """The model's last words this turn, from the Stop hook's input (its transcript)."""
    try:
        if sys.stdin.isatty():
            return ""
        hook = json.load(sys.stdin)
        text = hook.get("last_assistant_message") or ""
        if not text and hook.get("transcript_path"):
            for line in reversed(Path(hook["transcript_path"]).read_text().splitlines()[-50:]):
                row = json.loads(line)
                if row.get("type") == "assistant":
                    parts = [c.get("text", "") for c in row["message"].get("content", []) if c.get("type") == "text"]
                    if any(p.strip() for p in parts):
                        text = " ".join(parts)
                        break
        return " ".join(str(text).split())[:160]
    except (ValueError, OSError, KeyError, AttributeError):
        return ""


def credit(rcon: Rcon, status) -> None:
    """The credit lectern beside the build a finished request made (bridge/credits.py).
    Never stops the request from finishing."""
    from . import credits, live
    from .placing import take_snapshot
    if not credits.on() or not status.site or not status.entries:
        return
    try:
        entry = credits.biggest(status.entries)
        if not entry:
            return
        try:
            pos = player_view(rcon, status.player)[0] if status.player else None
        except RconError:
            pos = None

        def was(x, y, z):
            return (take_snapshot(rcon, [f"setblock {x} {y} {z} air"]) or {}).get((x, y, z))
        where = credits.place(rcon, entry, credits.about_request(status), pos, live.ground(), was=was,
                              block=credits.saved_world(rcon))
        stats.log_event("credits", entry=entry["id"], at=where)
    except (OSError, ValueError, KeyError, TypeError, RconError) as e:
        stats.log_event("credits", error=str(e)[:200])


def asker(rcon: Rcon, name: str | None = None) -> str:
    """Who a request is for: --player, else "me" (the phone page sets MC_PLAYER to
    its player), else nobody known, when the request's own signals go to everyone."""
    try:
        return resolve_player(rcon, name)
    except RconError:
        return ""


# Subagent types that look things up rather than build: no bar of their own.
NOT_BUILDERS = {"explore", "plan", "general-purpose", "claude-code-guide", "web-fetch",
                "statusline-setup", "fork", "claude"}


def hook_agent(payload: dict) -> str:
    """The builder a subagent hook is about ("formula-1:mclaren" is mclaren), or ""."""
    kind = payload.get("agent_type") or (payload.get("tool_input") or {}).get("subagent_type") or ""
    name = str(kind).rsplit(":", 1)[-1].strip()
    return "" if name.lower() in NOT_BUILDERS else name


def run_id(text) -> str:
    """A subagent's id as the hooks and TaskStop give it ("agent-ab12" or "ab12"): the hex part."""
    return re.sub(r"^agent[-_]?", "", str(text or "").strip().lower())


def helper_hook(rcon: Rcon, step: str) -> None:
    """A builder started (`hired`) or stopped (`left`, or `stopped` when Claude ended
    it with TaskStop), from the hooks: its bar goes up at once, so a turn that ends
    while it works leaves the status open (`status end` waits for helpers), and comes
    down when it stops. Reads the hook's JSON from stdin; quiet, and nothing to do
    when no status is open."""
    try:
        payload = json.load(sys.stdin)
        name = hook_agent(payload) if step != "stopped" else ""
        rid = run_id(payload.get("agent_id") if step != "stopped"
                     else (payload.get("tool_input") or {}).get("task_id"))
    except (ValueError, AttributeError):
        return
    with locked():
        status = Status.attach(rcon)
        if not status:
            return
        if step == "stopped":  # TaskStop names the run, not the agent: look it up
            name = status.runs.get(rid, "")
        if not name:
            return
        bar = agent_id(name)
        if step == "hired":
            if rid:
                status.runs[rid] = bar
            if bar not in status.agents:
                status.agent(name, "starting")
        elif bar in status.agents:
            status.agent_done(name)
            status.runs = {r: b for r, b in status.runs.items() if b != bar}
        status.save()
    if step == "hired":
        start_ticker()


def cmd_status(rcon: Rcon, args) -> None:
    """Open, update and close the on-screen status of a request with many steps."""
    if args.step in ("hired", "left", "stopped"):
        return helper_hook(rcon, args.step)
    stats.log_event("status", step=args.step, text=" ".join(args.text) or None,
                    doing=args.doing, eta=args.eta)
    if args.step == "start":
        text = " ".join(args.text)
        with locked():
            status = Status.attach(rcon)  # the prompt hook may have opened it already
            busy = status and status.helpers
            if busy and text:  # earlier work still under way: its bars stay, the title moves on
                print(f"Still under way: {status.request} ({', '.join(sorted(status.helpers))}); "
                      "the bar now names this request.")
                status.take_over(text)
            elif status and text and status.asked:
                status.plan = clean(text, REQUEST_KEPT)  # the bar keeps the words as said
            elif status and text:
                status.rename(text)
            elif not status:
                if not text:
                    raise SystemExit('status start needs what was asked: '
                                     'status start "<the request>"')
                status = Status(rcon, text, (0, 0, 0))
                status.start(place_marker=False)
            if not status.player:
                status.player = asker(rcon, args.player)
            if args.doing:
                status.agent("claude", args.doing, args.eta)
            elif text:
                status.tell("Started: " + text)
            if args.on or args.at or args.look or args.distance is not None:
                _, _, origin, facing, _, where = placement(rcon, args)
                if args.distance is not None and not (args.on or args.at or args.look):
                    origin = on_the_ground(origin)  # a player flying: the build starts on the ground below
                # Over the spot, before anything is built: this is where it will be.
                status.move(marker_spot(rcon, origin))
                print("Beacon is up {}. Build there with: --at {} {} {} --facing {}"
                      .format(where, *origin, facing))
            status.save()
        if "claude" in status.agents:
            start_ticker()
        return
    if args.step == "end":  # the turn is over: close whatever is still open
        from . import cadence
        from .status import clear_stale_done
        clear_stale_done(rcon)  # outcome bars an earlier request left behind
        with locked():
            status = Status.attach(rcon)
            if status and status.helpers:
                return  # agents are still at work in the background: not over yet
            Status.forget()
        if status and (status.site or status.failed):
            status.finish()
        elif status and not changed_in_game_since(cadence.arrival()):
            # A request for the game ended with nothing done in it: that is a failure the
            # model did not report. Say so, with the model's own last words as the reason.
            status.finish(failed=True, note=last_reply() or "nothing was done in the game")
        elif status:
            status.dismiss()
        return
    ticker = False
    with locked():
        status = Status.attach(rcon)
        if not status:
            if args.step == "fail":  # nothing open, but a failure is still shown
                from .status import alert
                note = " ".join(args.text)
                alert(rcon, note)
                rcon.command("tellraw @a " + json.dumps({"text": "! Claude: " + (note or "it failed"),
                                                         "color": "red"}))
                return
            raise SystemExit("No status is showing. Open one with: status start \"<the request>\"")
        if args.step == "at":
            status.move(tuple(int(v) for v in args.text[:3]))
            status.save()
        elif args.step == "agent":
            name, *doing = args.text
            if not doing:
                status.agent_done(name)
            else:
                status.agent(name, " ".join(doing), args.eta)
            status.save()
            ticker = True
        elif status.helpers and not args.force:
            # Agents are still at work (perhaps another session's): only say it.
            note = " ".join(args.text)
            if note:
                rcon.command("tellraw @a " + json.dumps({"text": "Claude: " + note,
                             "color": "red" if args.step == "fail" else "green"}))
            if not any(status.owners.get(a) == status.request for a in status.helpers):
                if "claude" in status.agents:
                    status.agent_done("claude")
                status.settle(closing=True)  # this request is over: name one still going
                status.save()
            print("Not closed: still working: " + ", ".join(sorted(status.agents))
                  + ". Remove each with `status agent <name>` first, or use --force.")
            return
        else:
            Status.forget()
    if ticker:  # after the lock is let go, so the ticker never holds it
        start_ticker()
    if args.step == "done":
        credit(rcon, status)
    if args.step in ("done", "fail"):  # the text, if any, is the line for chat
        status.finish(failed=args.step == "fail", note=" ".join(args.text))
