<!-- Copyright (c) 2026 Almoon-D. All rights reserved. -->

# Session 0 · Verification record

[Review](REVIEW.md) · [Programme](PROGRAMME.md) · [Reproduction notebook](PROBES.md)

## Local baseline

Tested the v0.27.0 runtime on Linux from `8bfefbf` using `uv sync --locked`, Node 26 from a separate tools directory, `make web-deps` and the installed Chromium. The planning documents were written during the baseline run. All application files, tests, lockfiles, workflows and settings stayed unchanged. Documentation checks were repeated on the completed set.

| Check | Result |
|---|---|
| `PLAYWRIGHT_CHROMIUM_EXECUTABLE=/usr/bin/chromium make check` | **Failed at Playwright.** The full command is red. |
| Ruff, strict mypy, import boundaries | 321 files formatted correctly, lint passed, 145 source files type checked, five contracts kept |
| Python | 1,400 passed, coverage 96.03% against 95% required |
| Web | ESLint and TypeScript passed. Vitest passed 212 tests in 21 files. Vite built with a chunk-size warning for a 1,540.90 kB minified entry bundle. |
| Browser | 77 of 79 passed. The two failures concern offline packs. The tests use intercepted services. |
| Extra five-plot browser run | Desktop Chrome and Pixel 7 emulation, CSS widths 1280 and 412. Save with duplicate, reload, edit, reopen and calculate passed on both. The farm endpoints were mocked with synthetic data from the separate API exercise. No live cartography, device or user validation. |

### Offline-pack failures

With the same browser and time limits, `cd web` followed by `npm run e2e -- e2e/packs.spec.ts:116 e2e/packs.spec.ts:170` reproduced both failures. On the full run the first test was still downloading at 192/301 files after its 60 s assertion budget. The isolated retry showed 207/301. The interrupted download case exhausted its 30 s test budget while waiting for progress, before the final resume assertions. The longer assertion timeout in that test does not extend its enclosing test budget.

In a separate copy outside the checkout, the same assertions passed with more time. The download and offline reload took 2.2 minutes. Interrupted download and resume took 59.0 seconds. The diagnostic used the same application, fixtures and Chromium, a separate local port, 240 s for the test and download budgets before the existing slow-test multiplier, and 15 s for general assertions. Neither test nor runner configuration changed in Git. These results support a timing explanation on this machine. They do not establish that the normal budgets are adequate.

These are pre-existing test paths on the unchanged application. No release or merge is proposed. Recheck on the supported device and CI runner with the repository time limits. Capture service-worker readiness, time per cached tile, download completion, offline reload, in-pack/out-of-pack requests, interruption, resume, duplicates and storage cleanup. Distinguish a slow runner from a stalled download before changing any budget. Keep `VERIFY-LIVE(offline-pack-phone)` open.

## Reproducibility limits

Probe 2 reproduced the stored grid, footprint count and candidate order on synthetic jobs before and after the national fixture. Rasterio emitted a georeferencing warning during the synthetic run. The persisted parcel transform matched the manifest in both cases. This does not verify every upstream warp. The optional single-job mode shares the same comparison code. No historical owner job was available.

## Handoff verification

The 13 ids are `m01`, `p01`, `m02`, `f01`, `h01`, `g01`, `m03`, `d01`, `h02`, `w01`, `w02`, `w03` and `w04`. Each rendered successfully and resolved to one active file. No id overlaps a completed session, maintenance or session 20. The programme lists every proposal, the required prior results occur earlier, and none was added to the active schedule. Readiness is separate from permission to implement. The common header still directs agents to merge by default. The explicit draft-only instruction in the programme and owner handoff takes precedence for the initial m01 trial.

Recheck the file resolution and template on this planning branch from the repository root.

```bash
python3 - <<'PY'
from pathlib import Path
import re, subprocess

sessions = Path("docs/sessions")
index = Path("docs/session-zero/PROGRAMME.md").read_text()
rows = re.findall(r"\[([a-z]\d\d)\]\(\.\./sessions/([\w-]+\.md)\)", index)
assert len(dict(rows)) == len(rows) == 13
assert {sessions / name for _, name in rows} == set(sessions.glob("[a-z][0-9][0-9]-*.md"))
for key, name in rows:
    file = sessions / name
    assert list(sessions.glob(key + "-*.md")) == [file]
    assert not (sessions / (key + ".md")).exists()
    assert not list((sessions / "done").glob(key + "-*.md"))
    result = subprocess.check_output(["make", "-s", "prompt", "S=" + key])
    assert result == (sessions / "_header.md").read_bytes() + b"\n" + file.read_bytes()
    text = file.read_text()
    assert re.findall("^## (.+)$", text, re.M) == ["Goal", "Read", "Build", "DO NOT BUILD", "Done when"]
    for path in re.findall(r"`((?:docs|src|tests|web|config)/[^\s`]+)`", text):
        assert Path(path).exists(), path
    assert key not in Path("docs/ROADMAP.md").read_text().split()
    print(key, name, "OK")
PY
```

All 19 copyright and release-note tests passed in the targeted rerun. Local links, entry and exit conditions, direct references, decision numbers, six notebook blocks and documentation-only diff were also checked. GitHub's prose-only CI path skips the application suite. A green documentation check does not overturn the local result.
