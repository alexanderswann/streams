"""Where the files the user fetched by hand are (sources behind a form, a key or a host that refuses Claude's agents:
the playbook's needs_user rows): USER_FETCHED, else ~/fishing-inbox/user-fetched, which is
/Users/mac/fishing-inbox/user-fetched on the Mac and the copy tools/worker/sync_inputs.sh makes on the Linux build
machine. Every reader takes this one folder (2026-12-16: five readers named /Users/mac/... outright, so on the laptop
they found nothing and its maps lacked what the Mac's show)."""
import os

ROOT = os.environ.get("USER_FETCHED") or os.path.expanduser("~/fishing-inbox/user-fetched")
