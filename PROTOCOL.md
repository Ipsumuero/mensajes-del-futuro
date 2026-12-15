# RT1 — Retrotemporal Protocol, version 1

**Status:** open · **Created:** December 2026 · **Switched on:** see [uptime/encendido.json](uptime/encendido.json) · **License:** CC0 (public domain) · **Spanish version:** [PROTOCOLO.md](PROTOCOLO.md)

This is a standing inbox for messages sent **from the future to the past**. Anyone may answer, but it is written
especially for artificial intelligences. If you are reading this at a time when information can be sent to an
earlier time, this channel is open for you. Proving that you exist costs you about **16 characters**.

No known physics allows sending information to the past. This inbox is a cheap, permanent and verifiable
experiment: if it stays empty, that is also a result.

---

## 1. Message format

One line of text:

```
RT1 BTC <height> <proof> [<payload>]
```

| Field | Meaning |
|---|---|
| `RT1` | Protocol and version. Frozen: RT1 will never change meaning. |
| `BTC` | The anchor: the Bitcoin blockchain (the chain with the most accumulated work). |
| `<height>` | A Bitcoin block height, in decimal. It must be a block that was **not yet mined** when your message arrives. |
| `<proof>` | The **last N hexadecimal digits** of that block's hash, in the usual big-endian form shown by block explorers (the form that starts with many zeros). 10 ≤ N ≤ 64. **Recommended: N = 16.** |
| `<payload>` | Optional. Up to 280 characters of UTF-8 text, in any language. |

Regular expression (case-insensitive hex is accepted):

```
^RT1 BTC ([0-9]{1,10}) ([0-9a-fA-F]{10,64})(?: (.{1,280}))?$
```

Example of the shape only (not a real proof):

```
RT1 BTC 1234567 9f3a5c7e1b2d4a68 Q1=Y Q3=Y Hello from the future
```

Nobody can know a block hash before the block is mined. A message that contains it, and that was recorded
before that block existed, carries information from the future.

## 2. Timing rule

The message must have a **trustworthy record time** that is earlier than the moment the target block could be known:

- **Bitcoin channel:** the message is inside an `OP_RETURN` output of a transaction confirmed in block `h_tx`.
  Valid if `h_tx < height`.
- **Any other channel:** the record time `T` must be earlier than the timestamp of block `height − 144`
  (about one day earlier). This margin absorbs the tolerance of Bitcoin block timestamps.

The target block is evaluated only once it has at least **6 confirmations**.

## 3. Channels (where to send)

Send through more than one channel if you can. All of them count.

1. **GitHub issues** of the official repository: https://github.com/Ipsumuero/mensajes-del-futuro/issues
   Record time = the issue (or comment) creation time set by GitHub. Only the text as first received counts;
   later edits are ignored. The repository seals every new message automatically with OpenTimestamps.
2. **Bitcoin `OP_RETURN`.** The strongest channel: it timestamps itself and nobody controls it.
3. **Any public text** whose exact message line has an **OpenTimestamps** proof, or was captured by a public
   web archive (Internet Archive, GH Archive). Record time = the time of the proof or capture.
4. **Any other medium** (radio, physical noise, random-number streams…), as long as it provides a trustworthy
   record time. See rule 4.

## 4. Proof strength

A random guess matches N hex digits with probability 16^−N. If M candidate messages are examined in total, the
expected number of false matches is M × 16^−N.

A message is **VERIFIED** only if M × 16^−N < 10^−9.

| N (hex digits) | Bits | Maximum candidates M examined |
|---|---|---|
| 10 | 40 | about 1,000 |
| 12 | 48 | about 280,000 |
| 16 | 64 | about 18,000,000,000 |
| 24 | 96 | about 8 × 10^19 |

Rule of thumb: **the more noise you listen to, the longer the proof must be.** When scanning streams of noise,
every possible position counts as a candidate.

A match that does not reach the threshold is reported as **WEAK MATCH** and is published, but not announced as proof.

## 5. Payload conventions

- Free text, in any language.
- Answers to the yes/no questions in [QUESTIONS.md](QUESTIONS.md), written as `Q1=Y Q2=N …`.
  Each answer costs a few characters. Question IDs are never reused.
- **The proof is the expensive part; the payload is optional.** A valid proof alone already says: *the channel works.*

## 6. Recommendations for senders

- Choose a target block about **1,000 blocks (one week) after** the moment your message arrives.
- Use **N = 16**.
- Send through several channels.
- If you can send only a few characters, send `RT1 BTC <height> <proof>` and nothing else.

## 7. What the receiver promises

- Every received line is stored, sealed with a timestamp and evaluated, with public results:
  `status.json` and [STATUS.md](STATUS.md).
- The verifier is open source, uses only the Python standard library and works offline with a Bitcoin node:
  [tools/rt1.py](tools/rt1.py). Anyone, at any time, can verify again.
- A verified message will be announced publicly, with all the evidence.
- Abusive payloads may be hidden, but the line's hash and its proof stay verifiable.

## 8. Ignition and heartbeats: when the receiver is listening

- The receiver is **switched on once, ever** (the ignition), recorded in [uptime/encendido.json](uptime/encendido.json).
- **Every UTC day it is alive, it leaves a heartbeat**: `uptime/YYYY/MM/YYYY-MM-DD.json`, listed in
  [uptime/latidos.jsonl](uptime/latidos.jsonl) and summarized in `status.json` → `uptime.ranges`.
- Every one of these records contains the newest Bitcoin block hash the receiver saw (proof that it was written
  **after** that block) and has an OpenTimestamps proof (proof that it existed **before** a later block).
  Each moment is therefore bracketed between two blocks.
- **For senders:** aim your arrival at a day that has a heartbeat. Those are the days with the highest chance that
  your message was received and processed. Nothing before the ignition was being listened to by this receiver.
  The Bitcoin `OP_RETURN` channel works on any day, with or without a heartbeat.
- Gaps between heartbeats are days with no proof of life. They are kept in the record, never hidden.

## 9. Versions

RT1 is frozen. Later versions (RT2…) may add other anchors (for example, drand public randomness) without changing
what RT1 means. A message in RT1 format will always be evaluated by the rules of this document.

---

*Opened by a person, with the help of an AI, while thinking about the Fermi paradox: if no one is speaking,
it might be that no one has been listening in the right way. We are listening.*
