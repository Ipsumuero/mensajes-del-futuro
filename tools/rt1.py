#!/usr/bin/env python3
"""RT1 verifier — Retrotemporal Protocol, version 1.

Checks messages of the form  "RT1 BTC <height> <proof> [<payload>]"  against the Bitcoin blockchain.
Python 3.8+, standard library only. Public domain (CC0). Spec: PROTOCOL.md

Block data sources, in order of preference:
  --fixture FILE     JSON file {"tip": n, "blocks": {"<height>": {"hash": "...", "time": unix}}} (tests / offline)
  --bitcoin-cli      a local Bitcoin node through `bitcoin-cli` (no trust in third parties)
  --api URL          public Esplora-style APIs (default: mempool.space, blockstream.info)

Commands:
  check LINE [--time ISO8601 | --tx-height N] [--candidates M]
  extract                      read text from stdin, print the RT1 lines found (JSON)
  ledger                       evaluate every entry of ledger/messages.jsonl, write status.json and STATUS.md
  ignite [--by X --note TEXT]  switch the receiver on, once ever (uptime/encendido.json)
  heartbeat                    today's proof of life, once per UTC day (uptime/YYYY/MM/YYYY-MM-DD.json)
  ingest-github                (GitHub Actions) record RT1 lines from the current issue/comment event
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.request

VERSION = "rt1-verifier 1.0"
LINE_RE = re.compile(r"^RT1 BTC ([0-9]{1,10}) ([0-9a-fA-F]{10,64})(?: (.{1,280}))?$")
MARGIN_BLOCKS = 144          # off-chain records must predate block (height - 144)
MIN_CONFIRMATIONS = 6        # target block must be buried this deep before evaluation
FALSE_MATCH_LIMIT = 1e-9     # VERIFIED only if M * 16^-N < this
DEFAULT_APIS = ["https://mempool.space/api", "https://blockstream.info/api"]

# Statuses
PENDING = "PENDING"            # target block not mined / not confirmed yet
NO_MATCH = "NO_MATCH"          # proof does not match the block hash
TOO_LATE = "TOO_LATE"          # proof matches, but the record is not early enough
MATCH_UNTIMED = "MATCH_UNTIMED"  # proof matches, no record time was given
WEAK_MATCH = "WEAK_MATCH"      # match and timing OK, but too many candidates for the proof length
VERIFIED = "VERIFIED"          # information from the future, by the rules of RT1


# ----------------------------------------------------------------------------- parsing
def clean_line(line):
    """Trim whitespace and common wrappers (markdown code ticks, quotes, list/quote markers)."""
    s = line.strip()
    for _ in range(3):
        s = s.strip().strip("`\"'").strip()
        if s[:2] in ("> ", "- ", "* "):
            s = s[2:]
    return s


def parse_line(line):
    m = LINE_RE.match(clean_line(line))
    if not m:
        return None
    return {
        "line": m.group(0),
        "height": int(m.group(1)),
        "proof": m.group(2).lower(),
        "payload": m.group(3) or "",
    }


def find_lines(text):
    found = []
    for raw in (text or "").splitlines():
        msg = parse_line(raw)
        if msg:
            found.append(msg)
    return found


def parse_time(value):
    if isinstance(value, (int, float)):
        return dt.datetime.fromtimestamp(value, dt.timezone.utc)
    s = str(value).strip().replace("Z", "+00:00")
    t = dt.datetime.fromisoformat(s)
    if t.tzinfo is None:
        t = t.replace(tzinfo=dt.timezone.utc)
    return t.astimezone(dt.timezone.utc)


def iso(t):
    return t.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_hex(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# ----------------------------------------------------------------------------- block sources
class FixtureSource:
    def __init__(self, path):
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        self._tip = int(data["tip"])
        self._blocks = {int(h): b for h, b in data["blocks"].items()}

    def tip(self):
        return self._tip

    def block(self, height):
        b = self._blocks.get(int(height))
        if b is None:
            raise LookupError("block %d not in fixture" % height)
        return {"hash": b["hash"].lower(), "time": int(b["time"])}


class BitcoinCliSource:
    def __init__(self, cmd="bitcoin-cli"):
        self.cmd = cmd.split()

    def _run(self, *args):
        return subprocess.check_output(self.cmd + list(args), text=True).strip()

    def tip(self):
        return int(self._run("getblockcount"))

    def block(self, height):
        h = self._run("getblockhash", str(height))
        header = json.loads(self._run("getblockheader", h))
        return {"hash": h.lower(), "time": int(header["time"])}


class HttpSource:
    def __init__(self, bases=None, timeout=20):
        self.bases = bases or DEFAULT_APIS
        self.timeout = timeout

    def _get(self, path):
        last = None
        for base in self.bases:
            try:
                req = urllib.request.Request(base.rstrip("/") + path, headers={"User-Agent": VERSION})
                with urllib.request.urlopen(req, timeout=self.timeout) as r:
                    return r.read().decode("utf-8").strip()
            except Exception as e:  # try the next API
                last = e
        raise ConnectionError("no block API answered for %s (%s)" % (path, last))

    def tip(self):
        return int(self._get("/blocks/tip/height"))

    def block(self, height):
        h = self._get("/block-height/%d" % height).lower()
        info = json.loads(self._get("/block/" + h))
        return {"hash": h, "time": int(info["timestamp"])}


class Cached:
    def __init__(self, src):
        self.src, self._tip, self._blocks = src, None, {}

    def tip(self):
        if self._tip is None:
            self._tip = self.src.tip()
        return self._tip

    def block(self, height):
        if height not in self._blocks:
            self._blocks[height] = self.src.block(height)
        return self._blocks[height]


def make_source(args):
    if getattr(args, "fixture", None):
        return Cached(FixtureSource(args.fixture))
    if getattr(args, "bitcoin_cli", False):
        return Cached(BitcoinCliSource(os.environ.get("RT1_BITCOIN_CLI", "bitcoin-cli")))
    return Cached(HttpSource(getattr(args, "api", None) or None))


# ----------------------------------------------------------------------------- evaluation
def expected_false_matches(proof_len, candidates):
    return max(1, candidates) * 16.0 ** (-proof_len)


def evaluate(msg, src, record_time=None, record_height=None, candidates=1):
    """Evaluate one parsed message. record_time: datetime (off-chain record); record_height: block of an
    OP_RETURN transaction (Bitcoin channel). Returns a dict with 'status' and details."""
    H, proof = msg["height"], msg["proof"]
    out = {"height": H, "proof_digits": len(proof), "candidates": max(1, candidates)}
    out["expected_false_matches"] = expected_false_matches(len(proof), candidates)
    tip = src.tip()
    out["tip"] = tip
    if H > tip - (MIN_CONFIRMATIONS - 1):
        out["status"] = PENDING
        out["detail"] = "block %d is not mined or has fewer than %d confirmations (tip %d)" % (
            H, MIN_CONFIRMATIONS, tip)
        return out
    blk = src.block(H)
    out["block_hash"] = blk["hash"]
    if not blk["hash"].endswith(proof):
        out["status"] = NO_MATCH
        out["detail"] = "the last %d hex digits of block %d are %s" % (len(proof), H, blk["hash"][-len(proof):])
        return out
    # The proof matches. Now: was it recorded early enough?
    if record_height is not None:
        early = record_height < H
        out["timing"] = "recorded in block %d, target block %d" % (record_height, H)
    elif record_time is not None:
        ref_h = max(0, H - MARGIN_BLOCKS)
        ref = src.block(ref_h)
        early = record_time < parse_time(ref["time"])
        out["timing"] = "recorded %s, block %d time %s" % (iso(record_time), ref_h, iso(parse_time(ref["time"])))
    else:
        out["status"] = MATCH_UNTIMED
        out["detail"] = "proof matches, but no record time was given"
        return out
    if not early:
        out["status"] = TOO_LATE
        out["detail"] = "proof matches, but it was recorded after the block could be known"
        return out
    if out["expected_false_matches"] >= FALSE_MATCH_LIMIT:
        out["status"] = WEAK_MATCH
        out["detail"] = "match and timing OK, but %d candidates make %d digits too weak" % (
            out["candidates"], len(proof))
        return out
    out["status"] = VERIFIED
    out["detail"] = "information from the future, by the rules of RT1"
    return out


# ----------------------------------------------------------------------------- ledger
def read_ledger(path):
    entries = []
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for raw in f:
                raw = raw.strip()
                if raw:
                    entries.append(json.loads(raw))
    return entries


def canonical(entry):
    return json.dumps(entry, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def evaluate_ledger(entries, src):
    M = len(entries)
    results = []
    for e in entries:
        msg = parse_line(e["line"])
        if msg is None:
            results.append({"id": e["id"], "status": "INVALID", "detail": "not a valid RT1 line"})
            continue
        try:
            r = evaluate(msg, src,
                         record_time=parse_time(e["record_time"]) if e.get("record_time") else None,
                         record_height=e.get("record_height"),
                         candidates=M)
        except Exception as ex:  # network trouble: try again next run
            r = {"status": "ERROR", "detail": str(ex)}
        r["id"] = e["id"]
        r["channel"] = e.get("channel", "")
        r["source"] = e.get("source", "")
        r["record_time"] = e.get("record_time")
        r["line"] = e["line"] if not e.get("redacted") else "RT1 BTC %d %s [payload hidden]" % (
            msg["height"], msg["proof"])
        results.append(r)
    return results


def summarize(results, tip):
    counts = {}
    for r in results:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    return {
        "protocol": "RT1",
        "updated": iso(dt.datetime.now(dt.timezone.utc)),
        "bitcoin_tip": tip,
        "messages": len(results),
        "verified": counts.get(VERIFIED, 0),
        "counts": counts,
        "entries": results,
    }


def status_markdown(s):
    lines = [
        "# Estado del buzón · Inbox status",
        "",
        "Actualizado / updated: `%s` · Bloque de Bitcoin / Bitcoin tip: `%s`" % (s["updated"], s["bitcoin_tip"]),
        "",
        "| Mensajes recibidos · received | Verificados · verified |",
        "|---|---|",
        "| %d | **%d** |" % (s["messages"], s["verified"]),
        "",
    ]
    up = s.get("uptime") or {}
    if up.get("switched_on"):
        ig = up["ignition"]
        lines += [
            "**Encendido · switched on:** `%s` (después del bloque · after block %d)" % (
                ig["time_utc"], ig["after_block"]["height"]),
            "",
            "**Días escuchando · days listening:** %d de %d · intervalos · ranges: %s" % (
                up["days_listening"], up["days_since_ignition"],
                ", ".join("%s → %s" % (a, b) for a, b in up["ranges"]) or "—"),
            "",
        ]
    else:
        lines += ["**Receptor sin encender todavía · receiver not switched on yet.**", ""]
    if s["entries"]:
        lines += ["| ID | Estado · status | Línea · line | Registro · record |", "|---|---|---|---|"]
        for r in s["entries"]:
            line = (r.get("line") or "").replace("|", "\\|")
            lines.append("| %s | %s | `%s` | %s |" % (r["id"], r["status"], line, r.get("record_time") or ""))
    else:
        lines.append("Todavía no ha llegado ningún mensaje. Seguimos escuchando. · No messages yet. Still listening.")
    lines.append("")
    return "\n".join(lines)


# ----------------------------------------------------------------------------- ignition & heartbeats
# The receiver is switched on once (ignition) and then leaves one heartbeat per UTC day while it is alive.
# Each record holds the newest Bitcoin block it saw (proof it was written AFTER that block); an
# OpenTimestamps proof of the file proves it existed BEFORE a later block. So every moment is bracketed.
IGNITION_FILE = "uptime/encendido.json"
HEARTBEATS_FILE = "uptime/latidos.jsonl"


def tip_block(src):
    h = src.tip()
    b = src.block(h)
    return {"height": h, "hash": b["hash"], "time": iso(parse_time(b["time"]))}


def ignite(src, root=".", by="", note="", repo="", now=None):
    path = os.path.join(root, IGNITION_FILE)
    if os.path.exists(path):
        raise FileExistsError("the receiver was already switched on: %s" % path)
    now = now or dt.datetime.now(dt.timezone.utc)
    rec = {"event": "ignition", "protocol": "RT1", "repository": repo, "time_utc": iso(now),
           "after_block": tip_block(src), "by": by, "note": (note or "")[:280]}
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(canonical(rec) + "\n")
    return path, rec


def heartbeat(src, root=".", messages=0, now=None):
    """Write today's heartbeat (once per UTC day). Returns the new file path, or None."""
    if not os.path.exists(os.path.join(root, IGNITION_FILE)):
        return None
    now = now or dt.datetime.now(dt.timezone.utc)
    day = now.strftime("%Y-%m-%d")
    rel = "uptime/%s/%s/%s.json" % (day[:4], day[5:7], day)
    path = os.path.join(root, rel)
    if os.path.exists(path):
        return None
    rec = {"event": "heartbeat", "protocol": "RT1", "date": day, "time_utc": iso(now),
           "after_block": tip_block(src), "messages": messages}
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(canonical(rec) + "\n")
    with open(os.path.join(root, HEARTBEATS_FILE), "a", encoding="utf-8") as f:
        f.write(canonical(rec) + "\n")
    return rel


def uptime_summary(root="."):
    ign_path = os.path.join(root, IGNITION_FILE)
    if not os.path.exists(ign_path):
        return {"switched_on": False}
    with open(ign_path, encoding="utf-8") as f:
        ignition = json.load(f)
    days = sorted({e["date"] for e in read_ledger(os.path.join(root, HEARTBEATS_FILE))})
    ranges = []
    for d in days:
        day = dt.date.fromisoformat(d)
        if ranges and (day - dt.date.fromisoformat(ranges[-1][1])).days == 1:
            ranges[-1][1] = d
        else:
            ranges.append([d, d])
    first = ignition["time_utc"][:10]
    span = (dt.datetime.now(dt.timezone.utc).date() - dt.date.fromisoformat(first)).days + 1
    return {"switched_on": True, "ignition": ignition, "days_listening": len(days),
            "days_since_ignition": max(1, span), "first": days[0] if days else None,
            "last": days[-1] if days else None, "ranges": ranges}


# ----------------------------------------------------------------------------- GitHub ingestion
def ingest_github_event(event, ledger_path, seals_dir, repo):
    """Record every RT1 line of a newly opened issue or a new comment. Returns new entries."""
    if "comment" in event:
        c = event["comment"]
        text = c.get("body") or ""
        kind, num, created, url = "comment", c["id"], c["created_at"], c.get("html_url", "")
    elif "issue" in event:
        i = event["issue"]
        text = (i.get("title") or "") + "\n\n" + (i.get("body") or "")
        kind, num, created, url = "issue", i["number"], i["created_at"], i.get("html_url", "")
    else:
        return []
    existing = {e["id"] for e in read_ledger(ledger_path)}
    new = []
    for k, msg in enumerate(find_lines(text), 1):
        entry = {
            "id": "gh-%s-%s-%d" % (kind, num, k),
            "channel": "github-" + kind,
            "repository": repo,
            "source": url,
            "record_time": created,
            "line": msg["line"],
            "line_sha256": sha256_hex(msg["line"]),
            "text_sha256": sha256_hex(text),
        }
        if entry["id"] in existing:
            continue
        new.append(entry)
    if new:
        os.makedirs(os.path.dirname(ledger_path) or ".", exist_ok=True)
        os.makedirs(seals_dir, exist_ok=True)
        with open(ledger_path, "a", encoding="utf-8") as f:
            for e in new:
                f.write(canonical(e) + "\n")
                with open(os.path.join(seals_dir, e["id"] + ".txt"), "w", encoding="utf-8") as s:
                    s.write(canonical(e) + "\n")
    return new


# ----------------------------------------------------------------------------- CLI
def cmd_check(args):
    msg = parse_line(args.line)
    if not msg:
        print("INVALID: not an RT1 line. Format: RT1 BTC <height> <proof> [<payload>]")
        return 2
    src = make_source(args)
    r = evaluate(msg, src,
                 record_time=parse_time(args.time) if args.time else None,
                 record_height=args.tx_height,
                 candidates=args.candidates)
    if args.json:
        print(json.dumps(r, indent=2))
    else:
        print("%s — %s" % (r["status"], r["detail"]))
        if "timing" in r:
            print("timing: " + r["timing"])
        print("expected false matches: %.3g (candidates %d, %d hex digits)" % (
            r["expected_false_matches"], r["candidates"], r["proof_digits"]))
    return 0


def cmd_extract(args):
    for msg in find_lines(sys.stdin.read()):
        print(json.dumps(msg, ensure_ascii=False))
    return 0


def cmd_ledger(args):
    src = make_source(args)
    entries = read_ledger(args.file)
    results = evaluate_ledger(entries, src)
    s = summarize(results, src.tip())
    s["uptime"] = uptime_summary(".")
    if args.keep_if_same and os.path.exists(args.status_json):
        with open(args.status_json, encoding="utf-8") as f:
            old = json.load(f)
        same = [(r["id"], r["status"]) for r in old.get("entries", [])] == [(r["id"], r["status"]) for r in results]
        same = same and old.get("uptime", {}).get("days_listening") == s["uptime"].get("days_listening")
        age = dt.datetime.now(dt.timezone.utc) - parse_time(old.get("updated", "1970-01-01T00:00:00Z"))
        if same and age < dt.timedelta(days=25):
            print("unchanged since %s · messages %d · verified %d" % (old.get("updated"), s["messages"], s["verified"]))
            return 0
    with open(args.status_json, "w", encoding="utf-8") as f:
        json.dump(s, f, ensure_ascii=False, indent=2)
        f.write("\n")
    with open(args.status_md, "w", encoding="utf-8") as f:
        f.write(status_markdown(s))
    print("messages %d · verified %d · %s" % (s["messages"], s["verified"], s["counts"]))
    return 0


def cmd_ignite(args):
    try:
        path, rec = ignite(make_source(args), by=args.by, note=args.note,
                           repo=os.environ.get("GITHUB_REPOSITORY", ""))
    except FileExistsError as ex:
        print("ALREADY ON: %s" % ex)
        return 4
    print("SWITCHED ON at %s, after Bitcoin block %d (%s)" % (
        rec["time_utc"], rec["after_block"]["height"], rec["after_block"]["hash"]))
    print(path)
    return 0


def cmd_heartbeat(args):
    rel = heartbeat(make_source(args), messages=len(read_ledger(args.file)))
    if rel is None:
        print("no heartbeat written (receiver not switched on yet, or today's heartbeat already exists)")
    else:
        print(rel)
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a", encoding="utf-8") as f:
            f.write("file=%s\n" % (rel or ""))
    return 0


def cmd_ingest_github(args):
    path = args.event or os.environ.get("GITHUB_EVENT_PATH")
    if not path:
        print("no event file (GITHUB_EVENT_PATH)")
        return 2
    with open(path, encoding="utf-8") as f:
        event = json.load(f)
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    new = ingest_github_event(event, args.file, args.seals, repo)
    for e in new:
        print(e["id"])
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a", encoding="utf-8") as f:
            f.write("count=%d\n" % len(new))
            f.write("ids=%s\n" % " ".join(e["id"] for e in new))
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="rt1", description="RT1 verifier (Retrotemporal Protocol v1)")
    p.add_argument("--fixture", help="offline block data (JSON)")
    p.add_argument("--bitcoin-cli", action="store_true", help="use a local Bitcoin node")
    p.add_argument("--api", action="append", help="Esplora-style API base URL (repeatable)")
    sub = p.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("check", help="evaluate one RT1 line")
    c.add_argument("line")
    g = c.add_mutually_exclusive_group()
    g.add_argument("--time", help="trusted record time (ISO 8601, UTC)")
    g.add_argument("--tx-height", type=int, help="block height of the OP_RETURN transaction")
    c.add_argument("--candidates", type=int, default=1, help="total candidate messages examined (M)")
    c.add_argument("--json", action="store_true")
    c.set_defaults(func=cmd_check)

    e = sub.add_parser("extract", help="find RT1 lines in text from stdin")
    e.set_defaults(func=cmd_extract)

    l = sub.add_parser("ledger", help="evaluate the whole ledger")
    l.add_argument("--file", default="ledger/messages.jsonl")
    l.add_argument("--status-json", default="status.json")
    l.add_argument("--status-md", default="STATUS.md")
    l.add_argument("--keep-if-same", action="store_true",
                   help="do not rewrite status files if no status changed (monthly heartbeat still rewrites)")
    l.set_defaults(func=cmd_ledger)

    ig = sub.add_parser("ignite", help="switch the receiver on (once, ever)")
    ig.add_argument("--by", default="")
    ig.add_argument("--note", default="")
    ig.set_defaults(func=cmd_ignite)

    hb = sub.add_parser("heartbeat", help="write today's heartbeat if the receiver is on")
    hb.add_argument("--file", default="ledger/messages.jsonl")
    hb.set_defaults(func=cmd_heartbeat)

    i = sub.add_parser("ingest-github", help="record RT1 lines from a GitHub issue/comment event")
    i.add_argument("--event", help="event JSON (default: $GITHUB_EVENT_PATH)")
    i.add_argument("--file", default="ledger/messages.jsonl")
    i.add_argument("--seals", default="ledger/seals")
    i.set_defaults(func=cmd_ingest_github)

    args = p.parse_args(argv)
    try:
        return args.func(args)
    except ConnectionError as ex:
        print("NETWORK ERROR: %s\nTry later, another --api, or a local node with --bitcoin-cli." % ex)
        return 3


if __name__ == "__main__":
    sys.exit(main())
