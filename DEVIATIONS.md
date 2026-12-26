# Deviations from the frozen plan

The plan is frozen in `HYPOTHESES.md` and `FREEZE.txt` (2026-12-21, OpenTimestamps proof). Each change after
the freeze is an entry here, appended, never edited. Entry times are read from the clock as the entry is written.

## 1. Meko engine version for the main grid (2026-12-26 09:03:45 UTC)

**What changed.** One line of `scripts/local_engine.sh`:
`APP=$SB/app/1.20261123.1/meko-1.20261123.1` became `APP=$SB/app/1.20261207.0/meko-1.20261207.0`.
sha256 of the script: before 40117f532dc1fcf14574b1254472e03692f9d88eb0594b8424b140115b8d239f (as listed in
FREEZE.txt), after d5bb7af9588598b2e4cf49dedaa95a7ac50d728c9915bfd4a7696d2b82ef6da2. Nothing else in code, prompts, conditions, worlds or scoring changed.
FREEZE.txt and its proof are unchanged.

**Why.** On 2026-12-26 the session container had been recreated, and the frozen release 1.20261123.1 can no
longer be downloaded: every yugabyte/meko release before 1.20261207.0 now returns 404 on GitHub. We kept no
copy of the old tarball. 1.20261207.0 is the oldest release still published.
`meko-1.20261207.0-linux-x64.tar.gz`, sha256 791f593ba9e33e25ec6946db94c4f0c66ca55cb340f971d42e46a563ce34521d,
matching the release's SHA256SUMS. A copy is kept outside the repository so this version cannot vanish too.

**Who decided.** The project owner approved the change on 2026-12-26 at 09:03 UTC.

**What it affects.** The runs of `meko_t1` and `meko_t0` in the main grid use 1.20261207.0. The runs of
`none`, `plain` and `pass_all` do not use Meko and had already finished before this entry. The pilots in
`HYPOTHESES.md`, experiment R and experiment R2 ran on 1.20261123.1. Comparisons inside the main grid are
between conditions run on the same engine version; comparisons with the pilot, R or R2 cross two versions.
