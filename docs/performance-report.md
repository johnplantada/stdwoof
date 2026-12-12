# my-pet performance report

**Date:** 7 December 2026. **Code:** `04d093b` on main.

This report covers the dog only (`mypet/`, started with `./pet`). The organism (`organism/`, `./grow`) has not been
profiled.

Since `04d093b` the game has gained sound, things in the room, a rare visitor in the background and a mind that decides
what the dog does. None of that is measured here. Links go to the code as it is on 12 December 2026.

Items 4 to 12 and 14 to 16 were read against the code on 12 December 2026. None of their fixes is in it.

## How this was measured

- Six profilers each covered one area:
  - rendering
  - terminal output
  - the live frame loop
  - memory
  - simulation and saves
  - mind calls and I/O
- Each finding was then given to a separate agent told to disprove it with its own scripts.
- **Verification coverage:** 49 of 51 findings were re-measured. Two were not, because I stopped the run early to save time; they are marked *unverified* below. The final step that looks for gaps did not run.
- **Load:** the machine was busy during the runs (load average 6–24). Absolute times run 1.2–2× high. Every comparison is an interleaved A/B, so the relative numbers hold.
- **Safety:** nothing in the repo or `~/.my-pet` was changed. All prototypes are in the scratchpad.

## Bottom line

- **The game is not slow.**
  - The code measured costs about **4 ms of CPU per frame**: **5.5–6% of one fast core**.
  - It sends about **280 KB/s** to the terminal.
  - Ghostty spends about as much again decoding and drawing those frames.
- **The 21% CPU seen earlier was not a bug.** That copy did the same work on the Mac's slow efficiency cores (see [The 21% puzzle](#the-21-puzzle)).
- **The biggest real cost was money, not CPU.**
  - Each mind call cost about **$0.18**, and 97% of that paid for Claude Code's own context, not the dog's prompt.
  - The test copy spent **$9.39 over 54 calls in 6.7 h**, after the Settings screen turned its mind on.
  - About 88% of that went to idle thoughts while nobody was at the keyboard.
  - Dollar figures are the list price `claude -p` reports. Under a subscription login they draw down usage limits instead of appearing on an invoice.
- **The main CPU waste:** the whole puppet is rebuilt and the whole picture resent 15 times a second, even when the dog is asleep and almost nothing moves.
  - Two small fixes cut a sleeping dog from **5.8% to about 0.7%** (measured).
  - Walking frames gain much less.

## Priorities

Gains don't add up linearly, because several fixes cut the same work. "Exact" means the output is byte-identical.

| # | Issue | Gain | Effort | Exact? | Verified |
|---|---|---|---|---|---|
| 1 | **Done** (`65036c3`). [Mind calls carry Claude Code's whole context](#1-mind-calls-carry-claude-codes-whole-context) | haiku $0.0105 → $0.00045 per call (one real call) | S | n/a | yes |
| 2 | **Done** (`65036c3`). [Idle thoughts when nobody is there](#2-idle-thoughts-when-nobody-is-there) | 2 h alone: 22 calls → 6 | S | n/a | yes |
| 3 | **Done** (`65036c3`). [Mind spend is invisible; `--no-mind` isn't sticky](#3-mind-spend-is-invisible-and---no-mind-isnt-sticky) | stops surprise spend | S | n/a | yes |
| 4 | [Still scenes redrawn and resent at 15 fps](#4-still-scenes-are-redrawn-and-resent-15-times-a-second) | sleep 5.8% → 2.0%, bytes −66%, Ghostty −62–69% | S | no (5 fps idle) | yes |
| 5 | [Puppet rebuilt every frame](#5-the-puppet-is-rebuilt-from-scratch-every-frame) | sleep 6.2% → 2.3% alone; 0.7% with #4 | S | yes, with the better fix | yes |
| 6 | [Picture drawn at 1.3× the art grid](#6-the-picture-is-drawn-at-13-the-arts-own-grid) | −29–31% CPU and bytes, every state | XS | no (design call) | yes |
| 7 | [Per-frame drawing extras](#7-smaller-exact-drawing-wins) | 0.1–0.5 ms each | XS–S | 6 of 8 | yes |
| 8 | [Roll-over spins backward after the trick](#8-roll-over-spins-the-dog-backward-afterwards) | −47% trick cost and a visible glitch fixed | XS | yes | yes |
| 9 | [Blocks mode rewrites every row, at 4× resolution](#9-blocks-mode-fallback-terminals) | −50–89% bytes, −0.3–0.9 ms | S–M | yes | yes |
| 10 | [Frame loop runs at 14.2 fps; first frame waits](#10-the-frame-loop-drifts-to-142-fps) | exact 15 fps, picture 71 ms sooner | XS | n/a | yes |
| 11 | [A stalled terminal freezes the game](#11-a-terminal-that-stops-reading-freezes-the-game) | robustness | S–M | n/a | yes |
| 12 | [Window drag rebuilds every cache](#12-a-window-drag-rebuilds-every-cache) | +190 MB → +17 MB footprint per drag | S | yes | yes |
| 13 | **Done** (`bd4b9d6`). [Saves: no fsync, corrupt file crashes startup](#13-saves-can-lose-or-brick-the-pet) | durability | S | n/a | yes |
| 14 | [Journal grows 5–6 MB/day](#14-the-journal-grows-without-limit) | 14 days in 3–7 MB, not ~80 MB | S | n/a | yes |
| 15 | [Time lost across Mac sleep](#15-mac-sleep-loses-time) | correctness | S | n/a | yes |
| 16 | [Small leftovers](#16-small-leftovers) | negligible when measured | XS | yes | yes |

Suggested order:

1. ~~Do #1–#3 now: they cost money.~~ Done in `65036c3`.
2. Do #4 and #5 together: they give most of the CPU win.
3. #6 is a look decision for you.
4. The rest can be done in any order.

---

## The 21% puzzle

**The issue.** The copy started at 10:11 (pid 48483) used about 21% of a core for 6¾ hours. Fresh copies of the same code measured 5–6%.

**What it was.** It was the same work, about 70 M instructions per frame, run on efficiency cores. There an instruction costs about 3× the CPU time; the measured range was 2.5–5.9×, depending on clock speed.

**Evidence**

- Instructions per frame are identical on E- and P-cores (+0.9%).
- A replica pinned to E-cores reproduces 17–23% CPU.
- The mind path costs only 0.015–0.03 ms per frame.
- There is no growth with uptime.
- The old code (`ee6bdf3`) needed 16–19% more instructions per frame than `04d093b`.

**Was anything wrong?** No.

- E-cores use about 4.5× less energy per frame, so the 21% overstates the real cost.
- `ps %CPU` swings about 3× with core placement for identical work.

**Fix**

- None needed in the code.
- To catch regressions, count instructions per frame (`proc_pid_rusage`) over a fixed set of scenes. That count is stable to ±0.2% between runs. Fail when a scene grows by more than 5%.
- Every fix below also cuts the instruction count, which helps on either core.

**Not verified directly.** The live process exited before the skeptics could sample it, so its core placement is inferred from replicas.

---

## 1. Mind calls carry Claude Code's whole context

**The issue.** [`mind.ask`](../mypet/mind.py#L410) runs a full `claude -p` and adds the dog's prompt with `--append-system-prompt`. Each call therefore loads:

- Claude Code's default system prompt and all its tools
- your MCP servers, skills and plugins
- your global `CLAUDE.md`

That comes to about 35K input tokens, of which the dog's own text is 1.4–2%. About 21.7K tokens are re-written to the 1-hour cache on every call.

**Evidence (measured)**

- Median cost: $0.179 per call.
- 97% of the dollars are cache writes for Claude Code's context.
- At the settings cap of 70 thoughts/h this would be about $12/h. (Note, 12 December 2026: 70 is not a limit in the
  code. The Thoughts an hour setting stops at 120, at `04d093b` and now. Whether the test copy was set to 70 is not
  known.)
- Up to 2.1 s of each call's latency is spent outside the API, starting MCP servers.

**Fix.** Build a minimal context in `mind.ask`:

```
claude -p --model M --effort low --output-format json --json-schema SCHEMA \
  --system-prompt "<dog's text>" --tools "" --safe-mode \
  --strict-mcp-config --disable-slash-commands \
  --max-budget-usd 0.05 --no-session-persistence
```

- Use `--system-prompt`, not `--append-system-prompt`.
- `--safe-mode` (or `CLAUDE_CODE_DISABLE_CLAUDE_MDS=1`) is needed to keep your `CLAUDE.md` out of the dog's voice. `--setting-sources` does not control it.

**Gain.** About $0.006–0.012 per call (estimated), 15–31× cheaper, and faster calls.

**Effort.** Small: one argv in one function.

**Risk.** One real call is still needed to confirm that `--json-schema` works with `--tools ""`. Reading the CLI code says it does, but no real call was made during the audit.

**Status: done in `65036c3`.**

- The call ([`mind.command`](../mypet/mind.py#L400)) uses the flags above, with the guard raised to `--max-budget-usd 0.25`. A review of the CLI's code found that a call reaching the cap is still paid for and its answer dropped, so the cap sits well above a normal call.
- One real haiku narration returned its structured answer in 2.3 s, with about 2,000 input tokens and 111 output tokens. It cost $0.00045 at list price, against $0.0105 measured earlier for a full-setup haiku call. That's one call, not an average.
- That call was made on `65036c3`. Since `14cd769` and `4bf6203` (10 and 11 December 2026) the same call also asks what
  the dog does next. Its cost has not been taken again here. Later calls are listed in
  [What a call costs](testing.md#what-a-call-costs).
- Opus has not been measured with the new setup. The CLI's price table puts it at about $0.02–0.04 a call.

---

## 2. Idle thoughts when nobody is there

**The issue.** A grown dog asks the mind for an idle thought every 150–300 s, whether or not anyone is there. Only the hourly cap limits it.

**Evidence (measured).** 49 of 54 calls ($8.27 of $9.39) were idle thoughts more than 33 minutes after the last key.

**Fix.** In `Mind.step`, right after `pet.canine.thought(...)`:

- When `why == "idle"` and the person is away (`focused is False`, or `now - seen_at > 600`), show the free local `_plain_thought` and skip the call.
- To keep some self-learning, let at most one unattended call through per hour.

**Gain.** About 88–90% fewer calls in unattended sessions. Together with #1, spend drops to cents per day.

**Effort.** Small.

**Related.** Chat makes 2 calls per sentence that the hourly cap doesn't count. Consider counting them.

**Status: done in `65036c3`, with one change from the fix above.** Review pointed out that a window out of focus may still be in sight, in a pane beside the one you type in. So "nobody there" means 10 minutes after the last key, click or return to the window; focus-out alone doesn't count.

- Left alone for 2 hours: 22 calls before, 6 after. Most of the 6 come in the first 10 minutes, then one an hour.
- With someone there: 25 calls, unchanged.
- These counts are from `65036c3`. Since `4bf6203` (11 December 2026) the mind is also asked when you do something, and
  when the dog's plan is done or on its last step while someone is there. Both stay under the hourly cap. The counts
  have not been taken again here.
- The chat calls were left as they were. Read again on 12 December 2026: at `04d093b` both calls were already added
  to the hour's count, and the cap never refused them. Since `4bf6203` a sentence makes one call, not two. It is still
  counted and still never refused.

---

## 3. Mind spend is invisible, and `--no-mind` isn't sticky

**The issue.** `--no-mind` only calls `turn(False)` once at startup (`main.py:859` in `04d093b`).

- The Settings screen still offers Mind.
- Toggling it saves `mind: true` to `settings.json` and starts making calls.
- Nothing on screen shows what has been spent.

The test copy was started with `--no-mind`. Its mind was switched on in Settings at 10:13:42, and it spent $9.39 with no visible sign.

**Fix**

- Show the running spend (the sum of `cost_usd` from `claude.raw`) on the Settings screen.
- Ask for confirmation when the mind is turned on.
- Optionally, lock Mind while `--no-mind` is given: show "off (--no-mind)" and don't persist the toggle. A ~10-line prototype adds a `forced` dict to `Settings`.

**Effort.** Small.

**Status: done in `65036c3`.**

- `--no-mind` locks the mind off for the run ([main.py:952](../mypet/main.py#L952)), the way environment variables lock other settings. Settings shows "set by --no-mind" and neither turns it on nor saves it.
- The Mind row shows the cost of this run's calls once one has been made.
- The confirmation step was left out on purpose. The lock covers the case that actually cost money, and a confirmation would add a step to the default.

---

## 4. Still scenes are redrawn and resent 15 times a second

**The issue.** `run()` always calls `step` and then `draw`, and `draw` always renders and sends the whole picture ([main.py:367–374](../mypet/main.py#L367)).

- Nothing throttles when the dog is asleep or the window loses focus.
- Still acts (sleep, lie, sit, idle, sad) were about 81% of the live dog's time.
- In those acts only 0.06–0.5% of pixels change per frame.

**Evidence (measured)**

- A sleeping dog costs the same as a running one: 5.8–6.3% of a core and 276–291 KB/s.
- Ghostty spends 3.2–3.5 ms per frame on it, about as much as the game itself.

**Fix.** Throttle the picture inside `Game.draw`. Keep `step` and the text rows every tick.

- Sleep and sad: draw every 3rd tick (5 fps). Sit, lie, watch, idle: every 2nd tick.
- Draw at once on any key, click, resize, act change, bubble change or settings screen.
- A skipped frame must write **nothing**. Even the synchronized-output pair and a cursor move cost Ghostty 2.4 ms, 69% of a full frame.
- Also skip frames whose `tobytes()` equals the last one sent and whose text rows are unchanged. The comparison costs 0.003 ms. Always resend after `layout()`.

**Gain (measured)**

- Sleep: 5.83% → 1.97% of a core (−66%), with 67% fewer bytes.
- Ghostty: −62–69%.
- About −54% over the live act mix (estimated).

**Effort.** Small, about 20 lines.

**Risk**

- Zs and breathing look steppier at 5 fps.
- Springs are safe: they substep at 240 Hz and reset only after a 0.5 s gap. Keep skips under 7 ticks.

**Note.** "Identical frames are re-encoded" (render:9) is part of this fix. It is the one *unverified* item here, but the output verifier checked the same mechanism.

---

## 5. The puppet is rebuilt from scratch every frame

**The issue.** [`dog.draw`](../mypet/dog.py#L853) runs every frame, even when the pose repeats. Asleep, 97% of poses repeat. Each frame it:

- rotates about 16 part canvases at SS=4 (about 1 Mpx)
- builds a `point(SOLID)` mask for each part and pastes it
- shrinks the result
- runs `paint()`: 11 `point` calls and about 20 `ImageChops` passes

**Evidence (measured).** `dog.draw` is 1.8–2.9 ms per frame, 62–93% of render time.

**Fix.** Memoize inside `dog.draw`:

- Key: the pose rounded to 0.5° (other floats to 0.01), plus `face.eyes`, `face.mouth`, `face.ball`, `ppu`, `grown` and `coat`.
- **Better variant (from the verifier):** on a miss, draw the *exact* pose and store it under the rounded key. Hit rates and savings are the same. Moving frames (wander, fetch, eat) then differ from the code measured by 0 px. With the profiler's version, which draws the rounded pose, they differed by 375–534 px.
- Use an `OrderedDict` LRU of 64–128 entries. Storing layers cropped to their bbox saves memory.

**Gain (measured)**

- In the real game, asleep: 6.18% → 2.29% (−63%).
- With #4 on top: about 0.7%.
- Sad −94%; sneak −87%; lie −38%.
- No gain while walking, and no measurable overhead.
- All 143 tests pass.

**Effort.** Small.

**Risk**

- Asleep, cached frames differ from exact frames by a median of 47 px out of about 7,000.
- A pose field missing from the key would show a stale dog. `draw` reads only the fields listed above.

---

## 6. The picture is drawn at 1.3× the art's own grid

**The issue.** [`MAX_PX_H = 260`](../mypet/main.py#L40), while the art is designed at `ART_K = 2.0` px per unit, which gives 200. Every full-frame step and every byte sent pays for 30% more rows and columns, and the terminal scales the picture up anyway.

**Fix.** Set `MAX_PX_H = round(100 * scene.ART_K)`, which is 200. That makes the art's density the single source of truth.

**Gain (measured)**

- −29–31% CPU and bytes in every state tested: about 1.2–1.5 ms per frame and 85–107 KB/s.
- 143/143 tests pass. Blocks mode is unaffected.

**Effort.** One line.

**Risk.** This is **a design call**, not a free win.

- The dog gets about 40% fewer pixels. The comparison sheets looked nearly the same.
- The HUD shrinks to about 87%.
- Middle grounds: 240 px saves 11%; 220 px saves 22%.

---

## 7. Smaller exact drawing wins

Each of these is verified. Six are byte-identical to the output of the code measured. The two that are not say so in
their row.

| Issue | Fix | Gain |
|---|---|---|
| `paint()` colours the whole 286×224 layer although the dog fills a fraction of it | Inside `draw()`, paint only the bbox crop plus ≥3 px of empty margin. Paste it back into a full-size layer so `scene.py` is unchanged. Fall back when the crop reaches an edge. | 0.45–0.55 ms/frame |
| Every part is rotated, masked and pasted every frame | In `_paste`, cache (rotated part, mask) keyed on the part plus the angle rounded to 0.5°. Bound the cache at about 8–12 MB. Not exact: it uses the rounded angle. | −24% idle, −28% sleep, −15% wander |
| Part canvases are bigger than the circle they turn in | In `_paste`, crop the *rotated* part to its bbox before the mask and paste. The proposed crop around the pivot **breaks odd-sided sheets**; don't use it. | ~0.2 ms/frame |
| Night stars: `_cycle` processes the whole frame to recolour 11 pixels ([scene.py:104](../mypet/scene.py#L104)) | Compute `mask.getbbox()` at the top of `_cycle` and work on the crop. About 4 lines. | 0.27 ms/frame at night |
| Dusk/night light multiplies the whole frame ([scene.py:1188](../mypet/scene.py#L1188)) | Cache the lit room and multiply only the drawn boxes. Defer this one: it needs box tracking for little gain. | 0.1–0.25 ms |
| Asleep, the bed rim is pasted through a full-frame RGBA mask ([scene.py:358](../mypet/scene.py#L358)) | Have `bed_front` return the cropped rim and its offset. | 0.12 ms (live size) to 0.4 ms (wide) |
| On walks, three full-width strips are alpha-pasted each frame | Paste the sky as opaque RGB. Keep only the rows inside each strip's alpha bbox. | 0.35–0.55 ms per walking frame |
| SS=4 supersampling ([dog.py:98](../mypet/dog.py#L98)) | SS=3 is safe (143 tests pass) but changes 6.6–7.9% of the dog's edge pixels. **This is a look call.** | −16% while moving |

---

## 8. Roll-over spins the dog backward afterwards

This one is a visual bug as well as a cost.

**The issue.** Roll-over ends at `roll = -360` ([dog.py:452](../mypet/dog.py#L452)). When the next act starts, the spring treats −360 → 0 as a jump and turns the dog back a full turn over about 23 frames: −309, −223, −148…

**Fix**

- In `Motion.apply` ([motion.py:66](../mypet/motion.py#L66)), take a jump in roll the short way round: `off = (off + 180) % 360 - 180`.
- Skip `layer.rotate` when `roll % 360 == 0`, but keep the drop to the ground. Rotating by −360 is byte-identical to not rotating.

**Gain (measured).** The trick's roll cost falls 47–49%, the backward spin disappears, and poses inside the trick are unchanged.

**Effort.** Two lines.

---

## 9. Blocks mode (fallback terminals)

This only matters outside kitty-protocol terminals.

**The issues**

- [`block_rows`](../mypet/main.py#L105) rebuilds and rewrites all 22–40 picture rows every frame through a per-cell Python loop, though only 4–10 rows change. That comes to 650–740 KB/s of escape codes, 2–2.3× kitty's bytes.
- The scene is drawn at 4× the cell resolution and then box-reduced. In tall windows it is upscaled ×2 and immediately shrunk again.

**Fix, in three safe steps**

1. Work from `small.tobytes()` and cache the escape string for each colour pair. There is no diff in this step and no risk. It cuts `block_rows` CPU by 38–45%.
2. Diff rows (or cells) against the last frame and write only what changed. Mark the rows under the speech bubble dirty when the bubble changes.
3. In `layout`, draw at 2× when `scene.pixel(band*8) > 1`; the output is byte-identical. Pass `upscale=False` so blocks mode gets the small image directly.

**Gain (measured).** −50–89% bytes, and −0.3 to −0.9 ms per frame from drawing at 2×.

**Effort.** Small to medium.

---

## 10. The frame loop drifts to 14.2 fps

**The issue.** `frame_end = last + 1/FPS` ([main.py:856](../mypet/main.py#L856)) sets each deadline from the moment `select` actually woke, and macOS wakes about 4 ms late.

- The rate settles at 14.16 fps.
- Under a lower QoS class it falls to about half.
- The first frame also waits a full frame: the picture appears 71 ms late.

**Fix.** Schedule on a `time.monotonic()` grid:

- Start with `frame_end = time.monotonic()`, so the first frame draws at once.
- After each frame, set `frame_end = max(frame_end + 1/FPS, time.monotonic())`. This drops a late frame rather than drawing two back to back.

**Gain (measured).** Exactly 15.000 fps, and the first picture 71 ms sooner.

**Effort.** A few lines.

**Note.** Exact 15 fps means 5.6% *more* frames, and so 5.6% more CPU. If you'd rather keep the CPU, set `FPS = 14` and the grid will hold it exactly.

---

## 11. A terminal that stops reading freezes the game

**The issue.** All output is a blocking write on the main thread. The macOS pty buffer holds 1 KB, and a frame is about 20 KB. If the terminal stops draining (a hung app, a SIGSTOP, ssh over a stalled link), the game freezes within about 30 ms:

- no steps
- no saves
- no input
- SIGTERM waits

**Severity.** Low to medium: it needs a terminal that stalls without closing. The needs lost are small (0.15 of 100 hunger for 40 s; 14 for 1 h).

**Fix, in two steps**

1. Always poll stdin at least once per frame, even when the frame is late. That is 3 lines.
2. Add a `TermOut` that opens the tty a **second** time with `O_NONBLOCK` and keeps a backlog. Skip `draw` (but still `step` and save) while frames are pending. **Don't** set `O_NONBLOCK` on fd 1: it shares its file description with stdin and the parent shell. Also cover the blocking `tcsetattr(TCSADRAIN)` at exit.

**Effort.** Small to medium.

---

## 12. A window drag rebuilds every cache

**The issue.** Each `SIGWINCH` triggers a full `layout()`, which rebuilds the room, light, checker, bed and window caches at every intermediate width. On a walk it also rebuilds three `_place` strips (12·w·h bytes each). macOS keeps the freed memory in the process footprint.

**Evidence (measured).** A drag during a walk adds about **+190 MB** of footprint, 6× the normal ~35 MB. A drag at night costs 260–280 ms of CPU.

**Fix**

- Debounce: during a drag, update the text layout at once but keep the picture size until 150–200 ms after the last `SIGWINCH`. The terminal scales the old picture meanwhile. That is about 20 lines.
- Rewrite `_checker` ([scene.py:89](../mypet/scene.py#L89)) with `bytes` slicing instead of a per-pixel generator. The cold build goes from 2.3–7.1 ms to about 0.01 ms. Then drop its `lru_cache`.
- Optional backstop: `os.environ.setdefault("PILLOW_BLOCK_SIZE", "256k")` before PIL is first imported.
- Caches: release the `_place` strips when the dog comes back in, and lower `head_part` from 64 to 16 entries. This only matters in stress cases such as growth plus many resizes, where caches hold about 25 MB.

**Gain (measured).** A drag during a walk leaves +17 MB instead of +190 MB. A drag at night costs 72–89 ms instead of 261–284 ms.

---

## 13. Saves can lose or brick the pet

**The issue.** All four saves (`brain.save`, `Memory.save`, `Store.save`, `Settings.save`) write a `.tmp` file and rename it, but never `fsync`.

- After a power cut or kernel panic, APFS can keep the rename with empty data.
- The skeptic reproduced both failure modes in the real game:
  - An empty `pet.json` makes `./pet` **crash on start**.
  - An empty `memory.json` **silently erases** every memory.

Separately, unchanged state is rewritten every 30 s with the slow pure-Python `json.dump(indent=1)`: about 225 MB of SSD writes a day, with negligible CPU.

**Fix.** Add one `write_json` / `read_json` pair in `brain.py` and use it in all four places.

- **`write_json`:** build the string once with `json.dumps` and return early if it matches the last save. Otherwise write it in one call, then `flush`, `os.fsync`, keep the previous good file as `.bak`, and `os.replace`.
- **`read_json`:** on `JSONDecodeError`, fall back to `.bak`.

**Gain.** Durable saves for about +0.2 ms per 30 s, and about 90% fewer writes.

**Effort.** Small.

**Status: done in `bd4b9d6` (10 December 2026), as `write` and `read` in `mypet/files.py`, with three changes from the fix above.**

- On a Mac it uses `F_FULLFSYNC`, because `fsync` leaves the data in the drive's own cache. It took 4.7 ms (median) for a 12 KB file, against 0.05 ms for `fsync`.
- A damaged file never replaces the good `.bak`; it is kept as `.damaged`. If `pet.json` and its `.bak` are both damaged, the game says so and stops.
- `pet.json` is still written every 30 s, because it holds the time it was saved. The other files are skipped when unchanged. The drop in writes was not measured.

---

## 14. The journal grows without limit

**The issue.** The journal is the only thing on disk that grows: 4.6–6.5 MB a day (measured), about 80–115 MB at the 14-day retention. Old days are pruned only at startup, so a game left open never prunes.

**Fix.** In `journal.py`, on the day change in `write()` (and in `open()`), start a daemon thread that:

- gzips each closed day at level 6
- keeps the newest `KEEP_DAYS` files

`journal.show` then reads `.jsonl.gz` files with `gzip.open`.

**Gain (measured).** Closed days shrink by 90–97%, so 14 days fit in 3–7 MB. Dropping the fixed word fields from `decide` lines would cut a day's file by another 20%.

---

## 15. Mac sleep loses time

**The issue.** `Pet.tick` clamps `dt` to 1 s ([brain.py:1387](../mypet/brain.py#L1387)). If the Mac sleeps with the game open, needs and traits advance 1 s for the whole gap, while timers and memory fade jump the full gap.

**Fix.** In `Game.step`, detect a gap in *real* time (`dt > 5 s`) and hand it to `pet.away(...)`, as a reload already does.

**Don't use the profiler's fix** (calling `away` inside `tick` when `dt > 1`). It breaks `--speed`. Add two tests: an 8 h sleep, and `--speed 60`.

**Effort.** Small. There is no CPU impact.

---

## 16. Small leftovers

All are verified, exact and negligible in the code measured.

- **Side panel re-wraps its text every frame** (0.25 ms per frame while the panel is shown). In `Game.panel_lines`, memoize on `(rows, width, len(log))` plus the identity of the last entry.
- **`Episodes.tidy` is O(n²)** at the 200-memory cap ([episodes.py:101](../mypet/episodes.py#L101)). Replace `any(r is k …)` with an `id()` set. It is exactly equivalent and goes from 0.35 to 0.06 ms per new memory.
- **The first frame after each idle wake** costs about 80 µs more (cold caches). That's normal. Benchmark with paired cold and hot frames, not a hot loop.

## Investigated and not worth doing

- **Changing kitty compression.** zlib level 1 is already the right trade. Level 6–9 cuts bytes 40–50% but adds 1–5 ms. PNG costs 2–3× the CPU.
- **Shared-memory transmission (`t=s`).** It would cut encode CPU about 5×, but it risks leaked shm objects and doesn't work over ssh.
- **A static room image plus a small dog patch.** It saves little. The room still has to be resent on every light, HUD or star change, and it risks seams.

## Unverified

- **render:9 (identical frames are re-encoded).** It is covered by #4, whose verifier measured the same mechanism.
- **render:12 (the 21% is about 4× headless).** Other verifiers' measurements settle this; see [The 21% puzzle](#the-21-puzzle).

Prototypes, scripts and raw numbers for every item are in `/private/tmp/claude-501/s/222852286223/scratchpad/perf/` (scratch; a reboot may clear it).
