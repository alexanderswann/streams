# A second build machine: the Windows laptop (WSL2 Ubuntu)

The Mac has two build slots and is shared with other work. The laptop builds whole maps; finished maps come back to the
Mac, which promotes them and publishes as always. The publish guard, the freeze and the gate stay on the Mac. Nothing
is ever published from the laptop.

```
laptop (WSL2 Ubuntu)                          Mac
setup_worker.sh   once                        pull_map.sh <host> <map> <clone>   rsync over ssh, checked
build_map.sh <map>  full build + checks  -->  run_promote.sh map <clone> <map> --from 02f_known_falls
                                              rebuild from 02f, checks, publish (the overview)
```

## 1. On Windows (you)

1. Install WSL2 with Ubuntu: `wsl --install -d Ubuntu` in an administrator PowerShell, then restart.
2. Give WSL2 enough memory and turn on mirrored networking. Make `C:\Users\<you>\.wslconfig` contain:
   ```
   [wsl2]
   memory=24GB          # about 3/4 of the laptop's memory; WSL2's default is half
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
The setup ends with `SETUP OK`, or with a list of problems. It installs Miniforge and Python 3.11.5 into `~/miniforge3`,
clones the project into `~/Fishing` with the Mac's exact package versions, and sets the lidar store to
`~/fishing-lidar` (the Mac uses its external drive). It runs again safely.

**The two key files.** Copy these from the Mac yourself (for example with AirDrop to Windows, then into Ubuntu). The
scripts only check that they exist; they never read, print or copy them.
- `~/.config/usgs/api_key`
- `~/.config/fcc/bdc_api`

Then run `chmod 600 ~/.config/usgs/api_key ~/.config/fcc/bdc_api`, and run `bash setup_worker.sh` again: step 8 should
say `present` for both.

**SSH from the Mac.** Add the Mac's public key to `~/.ssh/authorized_keys` in Ubuntu. On the Mac, give the laptop a
name in `~/.ssh/config` (for example `Host laptop`) and add the same SSH connection in the Claude app. Test it with
`ssh laptop 'zsh ~/Fishing/tools/worker/selftest.sh'`. It should end with `all checks ok on Linux`.

## 3. Building a map (the overview session, over SSH)

```bash
ssh laptop 'zsh ~/Fishing/tools/worker/build_map.sh feather_yuba'
```
This builds the map on main's code (the laptop's copy is brought up to GitHub's main first) and runs the same check as
a hand-in (`audit/scripts/check_build.sh`). The build keeps running after SSH disconnects. Check on it with:
```bash
ssh laptop 'zsh ~/Fishing/tools/worker/build_map.sh status feather_yuba'
```
The build records its result in `data/worker_<map>.json`. Logs are in `~/fishing-logs/` and `~/Fishing/data/`.

## 4. Bringing it to the Mac (the overview session)

```bash
zsh /Users/mac/Fishing/scripts/baseline.sh clone <newest pub_ baseline> /Users/mac/fishing-scratch-worker-feather_yuba
```
```bash
zsh /Users/mac/Fishing/tools/worker/pull_map.sh laptop feather_yuba /Users/mac/fishing-scratch-worker-feather_yuba
```
`pull_map.sh` copies nothing unless the build ended well, nothing is still running, and the laptop's code is exactly
the Mac's main. It copies the map's `data/raw`, `data/derived`, `output`, its outline files, any national downloads
the Mac lacks, and the logs and build check. A second pass with checksums proves the copy is equal. Then:
```bash
zsh /Users/mac/Fishing/scripts/run_promote.sh map /Users/mac/fishing-scratch-worker-feather_yuba feather_yuba --label worker_feather_yuba --from 02f_known_falls --dry-run
```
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
2. Mac: clone a baseline twice, as A and B. Run `pull_map.sh laptop s_sierra_test A`, then copy A's
   `data/raw/s_sierra_test` into B.
3. Mac: in B, `NET_FAIL=1 ./run_area.sh s_sierra_test 03_hydrology` through `scripts/scratchrun.sh`. With
   `NET_FAIL=1` every download is the laptop's saved copy, so only the machine differs.
4. Run `compare_builds.py compare A B s_sierra_test`. Pass: 0 mi of line farther than 3 ft, and no fish score or
   water class moves.
