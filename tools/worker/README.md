# A second build machine: the Windows laptop (WSL2 Ubuntu)

The Mac has two build slots and is shared with other work. The laptop builds whole maps; finished maps come back to the
Mac, which promotes them and publishes as always. The publish guard, the freeze and the gate stay on the Mac. Nothing
is ever published from the laptop.

```
laptop (WSL2 Ubuntu)                               Mac
setup_worker.sh   once
build_map.sh <map>   full build + checks
push_map.sh <mac> <map>   -- rsync, files only -->  ~/fishing-inbox/maps/<map>/  (the laptop's key can do nothing else)
                                                   receive_map.sh <map> <clone>   verify, make the clone, move in
                                                   run_promote.sh map <clone> <map> --from 02f_known_falls
                                                   rebuild from 02f, checks, publish (the overview)
```
A Claude session on the laptop (Remote Control) runs the laptop's column itself, inside WSL, with you approving.

## 1. On Windows (you)

1. Install WSL2 with Ubuntu: `wsl --install -d Ubuntu-24.04` in an administrator PowerShell, then restart.
2. Give WSL2 enough memory and turn on mirrored networking. Make `C:\Users\<you>\.wslconfig` contain:
   ```
   [wsl2]
   memory=26GB          # of the laptop's 32 GB; WSL2's default is half
   processors=14        # of its 16 cores
   swap=16GB
   networkingMode=mirrored
   vmIdleTimeout=-1     # keep the Linux side running when no window is open
   ```
   Then run `wsl --shutdown` and open Ubuntu again.
3. Settings > System > Power: when plugged in, never sleep. (`build_map.sh` also keeps Windows awake while a build
   runs.) Keep the laptop on mains power.
4. Disk: a big map needs about 15 GB in Ubuntu, plus its lidar tiles. Builds run on the Linux disk (`~/Fishing`),
   never under `/mnt/c`, which is about 10 times slower.

## 2. In Ubuntu (you, once)

```bash
sudo apt-get update && sudo apt-get install -y openssh-server && sudo systemctl enable --now ssh
```
```bash
curl -fsSLO https://raw.githubusercontent.com/alexanderswann/streams/main/tools/worker/setup_worker.sh
```
```bash
bash setup_worker.sh
```
If sudo needs your password (a Claude session can't type it), step 1 prints the apt command to run yourself.
Run that, then run the setup again. Before the worker scripts are on main, test them from their branch:
`git -C ~/Fishing fetch origin worker-setup && git -C ~/Fishing checkout worker-setup`, then
`WORKER_BRANCH=worker-setup bash ~/Fishing/tools/worker/setup_worker.sh`. build_map.sh then builds that branch
(worker.env remembers it). Run the setup again with `WORKER_BRANCH=main` once they are on main.
The setup ends with `SETUP OK`, or with a list of problems. It installs Miniforge and Python 3.11.5 into `~/miniforge3`,
clones the project into `~/Fishing` with the Mac's exact package versions, and sets the lidar store to
`~/fishing-lidar` (the Mac uses its external drive). It runs again safely.

**The two key files.** Copy these from the Mac yourself (for example with AirDrop to Windows, then into Ubuntu). The
scripts only check that they exist; they never read, print or copy them.
- `~/.config/usgs/api_key`
- `~/.config/fcc/bdc_api`

Then run `chmod 600 ~/.config/usgs/api_key ~/.config/fcc/bdc_api`, and run `bash setup_worker.sh` again: step 8 should
say `present` for both.

**SSH to the Mac, locked.** For push_map.sh the Mac has Remote Login on, and the laptop's key in its
`~/.ssh/authorized_keys` with `restrict` and a forced command (`/Users/mac/bin/fishing-inbox-only.sh`). That key can
only run an rsync that receives into `/Users/mac/fishing-inbox`: no shell, no other folder, no reading. In Ubuntu,
make the key with `ssh-keygen -t ed25519` and name the Mac in `~/.ssh/config` (for example `Host mac`).
**Optional, SSH to the laptop** (pull_map.sh, or the Claude app's SSH connection from the Mac): add the Mac's public key to `~/.ssh/authorized_keys` in Ubuntu. On the Mac, give the laptop a
name in `~/.ssh/config` (for example `Host laptop`) and add the same SSH connection in the Claude app. Test it with
`ssh laptop 'zsh ~/Fishing/tools/worker/selftest.sh'`. It should end with `all checks ok on Linux`.

## 2b. Inputs from the Mac (you, once; then before every build)

Some files the steps read are never downloaded by a step. They exist only on the Mac: the files you fetched by hand
(`~/fishing-inbox/user-fetched/`), ScienceBase files (that host refuses Claude's agents by name), the insect summary,
and stocking histories. `tools/worker/inputs.txt` lists them; `sync_inputs.sh` copies them from the Mac to the laptop.
The laptop's first key may only *send into* the Mac's inbox, so this needs a second key that may only *read* those
folders.

On the laptop (Ubuntu), make the key (no passphrase: builds run unattended):
```bash
ssh-keygen -t ed25519 -N '' -C fishing-laptop-inputs -f ~/.ssh/fishing_inputs
```
```bash
cat ~/.ssh/fishing_inputs.pub
```
On the Mac, install the read-only forced command from this branch, then add one line to `~/.ssh/authorized_keys`:
```bash
cp /path/to/checkout/tools/worker/mac/fishing-inputs-readonly.sh /Users/mac/bin/ && chmod 755 /Users/mac/bin/fishing-inputs-readonly.sh
```
```
restrict,command="/Users/mac/bin/fishing-inputs-readonly.sh" ssh-ed25519 AAAA...(the .pub line's key)... fishing-laptop-inputs
```
That key can run only `rsync --server --sender` (reading) on `/Users/mac/Fishing/data/raw`,
`/Users/mac/fishing-inbox/user-fetched` and `/Volumes/Extreme/Claude/Fishing/downloads` (stored layers saved as files
on the drive: every file a row of `data/stored_layers.csv` names is copied to `~/fishing-stored-files`, which
`build_map.sh` gives `stored.py` as `STORED_FILES`). It cannot write, delete, follow a link out, or run anything else. Every request
is logged in the inbox's `.access.log`.

Then, on the laptop, before a build (never while one runs):
```bash
zsh ~/Fishing/tools/worker/sync_inputs.sh mac@192.168.1.71
```
It copies only what differs (by checksum). It keeps any file it replaces or removes in `~/fishing-inputs-old/<time>/`.
A rerun after a drop finishes the job. Last it verifies every entry by checksum against the Mac. `verify` checks
without copying. `build_map.sh` records the inputs' sha256 when a build starts. `push_map.sh` refuses if they changed
during the build. `receive_map.sh` on the Mac refuses the map when they differ from the Mac's own.

## 3. Building a map (the laptop's Claude session, in WSL)

```bash
zsh ~/Fishing/tools/worker/build_map.sh feather_yuba
```
This builds the map on main's code (the laptop's copy is brought up to GitHub's main first) and runs the same check as
a hand-in (`audit/scripts/check_build.sh`). The build runs on in the background, even after the window or an SSH
call closes. Check on it with:
```bash
zsh ~/Fishing/tools/worker/build_map.sh status feather_yuba
```
It shows the step running now and the logs' newest NOTE, RETRY and FAILED lines. Under each FAILED line, a `why:`
line gives the step's own last words. A download step is tried again only when the network failed it; anything
else, such as 00_area.py refusing an outline too big for one box, stops at once. The build records its result in
`data/worker_<map>.json`. Logs are in `~/fishing-logs/` and `~/Fishing/data/`.

## 4. Bringing it to the Mac

On the laptop, once the build ended well:
```bash
zsh ~/Fishing/tools/worker/push_map.sh mac feather_yuba
```
It sends nothing unless the build ended with exit 0, nothing is still running, and the code is GitHub's main (or the
`WORKER_BRANCH`) with no local changes. It sends `maps/feather_yuba/` into the Mac's inbox: the map's `data/raw`,
`data/derived` and `output`, its outline files, the national files of its HU4 units and the ones this build
downloaded, the logs and the build check. Last it sends `MANIFEST.json`, which holds the commit, the build record, and
every file's size and sha256. Only changed files travel. The Mac's rsync is openrsync, so it speaks protocol 29.

On the Mac, the overview session:
```bash
zsh /Users/mac/Fishing/tools/worker/receive_map.sh feather_yuba /Users/mac/fishing-scratch-worker-feather_yuba
```
It changes nothing unless the inbox verifies: the manifest's commit is the Mac's main (`EXPECT=<commit>` for a branch
test), the build ended well, and every file is there with its size and sha256, and nothing else is. The inputs no step downloads
(`inputs.txt`, as the laptop's build found them) must equal the Mac's by sha256 (histories marked `copy-only` are only
shown). `INPUTS_UNCHECKED=1` takes a push that carries no input checksums (a build on a commit from before them), and
says so. Then it makes the
clone root from the newest `pub_*` baseline (or fills one that exists), sets its `scripts/` to that commit, and moves
the files in. National files go in only where the clone lacks them. It empties the inbox and prints:
```bash
zsh /Users/mac/Fishing/scripts/run_promote.sh map /Users/mac/fishing-scratch-worker-feather_yuba feather_yuba --label worker_feather_yuba --from 02f_known_falls --dry-run
```
(`pull_map.sh` does the same as push + receive the other way, for when the Mac can reach the laptop.)
Run it once more without `--dry-run`, then rebuild from `02f_known_falls` (run_area.sh or batch.sh), and publish as
usual. `promote.py map` takes `data/` only. The base steps (DEM, hydrology, drops: 00_area to 04b) write only `data/`,
so the laptop saves the Mac all of those; the Mac redraws everything from 02f on, so every published file comes from
the Mac.

## What differs on Linux, and what doesn't

- The drivers run the same on both. `scripts/oscompat.sh` holds the few commands that differ (`cp -c`, `md5 -q`,
  `date -r`, `stat -f`, `lsof`, `taskpolicy`, BSD `mktemp -t`, `/private/tmp`). On the Mac, every one of these is the
  command the scripts ran before.
- On the laptop the project lives in `~/Fishing` (or wherever `FISHING_ROOT` says), the build slots in
  `/tmp/fishing-build-slots`, and the lidar store in `~/fishing-lidar`.
- The libraries are the same versions. The Python packages carry their own GDAL, PROJ and GEOS, and `setup_worker.sh`
  checks them against the Mac's. Linear algebra (numpy) uses Apple's Accelerate on the Mac and OpenBLAS on Linux, and
  the maths library differs too. So a fitted value can differ in its last digit. `compare_builds.py` measures what
  that does to lines, scores and flows.
- The Mac's rsync is openrsync (protocol 29). push_map.sh uses only `-r -l -t --delete -R` with `--protocol=29`,
  tested from GNU rsync 3.5 through the forced command. The fallback is the Extreme drive by hand: copy
  `~/fishing-outbox/maps/<map>/` and `~/fishing-outbox/MANIFEST_<map>.json` (as `MANIFEST.json`) into the Mac's
  inbox `maps/<map>/`, then run receive_map.sh.
- Saved downloads (netfetch's last good copies) are named by a hash of the request. A box reprojected on the laptop
  can differ from the Mac's in a last digit, so floats count to 10 significant digits in that name. The names from
  before stay readable, so the Mac's existing copies still serve offline runs.
- The two machines' GDAL builds compress GeoTIFFs differently: the same cells in other bytes. compare_builds.py
  reads rasters, GeoPackages and tables whose bytes differ, and counts the same content as the same.
- The fish-score diagram uses Helvetica Neue, which Linux lacks. That doesn't matter: the Mac redraws it after
  promotion.
- Mac-only on purpose: `publish_site.sh`, `phone_sync.sh`, `promote.py`, `15_preview.py`, `backup_to_x10.sh`.

## Checking a laptop build against a Mac build

```bash
/Users/mac/Fishing/.venv/bin/python /Users/mac/Fishing/tools/worker/compare_builds.py compare <Mac root> <pulled clone root> <map>
```
This lists the files that are the same bytes and the ones that differ, the miles of drawn line farther than 3 ft
from the other build's, and each reach's scores, flows and water classes, compared reach by reach.

**Acceptance test, once the laptop is set up.** It uses the small test box `s_sierra_test` (Three Rivers to Mineral
King, about 400 sq mi; 14 minutes on the Mac). Both machines compute from the same downloads:
1. Laptop: `zsh ~/Fishing/tools/worker/selftest.sh`, then `zsh ~/Fishing/tools/worker/build_map.sh s_sierra_test`.
2. Laptop: `push_map.sh mac s_sierra_test`. Mac: `receive_map.sh s_sierra_test A`, then clone a baseline as B
   and copy A's `data/raw/s_sierra_test` and `scripts/` into B.
3. Mac: in B, `NET_FAIL=1 ./run_area.sh s_sierra_test 03_hydrology` through `scripts/scratchrun.sh`. With
   `NET_FAIL=1` every download is the laptop's saved copy, so only the machine differs.
4. Run `compare_builds.py compare A B s_sierra_test`. Pass: 0 mi of line farther than 3 ft, and no fish score or
   water class moves.

## The worker decides nothing (the user, 2026-12-03)

"the other laptop is your slave it should be making no decsions of its own you tell it what to do and it does it, no
more questions coming up over therer they will all run through you".

- The worker runs exactly what the Mac's overview session sends: a frozen `worker-build-<sha>` branch, the area, the
  start step and the checks. Nothing else.
- It writes no code, edits nothing on the branch, picks no area, step, order or retry on its own, and asks its own
  user nothing about the work.
- Every question, failure, choice or surprise goes to the overview as a message, with the log tail and the exact
  error. Then the worker waits for the overview's instruction. The overview decides, or asks the user on the Mac.
- It returns results only through the inbox (`handins/<area>/`) and the frozen branch push, then reports "done" with
  sha256 sums.
- Network or disk trouble: retry once as `netfetch` does, then report. Never work around a failure on its own.
