"""Where the files the user fetched by hand are (sources behind a form, a key or a host that refuses Claude's agents:
the playbook's needs_user rows): USER_FETCHED, else ~/fishing-inbox/user-fetched, which is
/Users/mac/fishing-inbox/user-fetched on the Mac and the copy tools/worker/sync_inputs.sh makes on the Linux build
machine. Every reader takes this one folder (2026-12-16: five readers named /Users/mac/... outright, so on the laptop
they found nothing and its maps lacked what the Mac's show)."""
import os

ROOT = os.environ.get("USER_FETCHED") or os.path.expanduser("~/fishing-inbox/user-fetched")


def folder(state, *rest):
    """<ROOT>/<state>/<rest...>, the state's folder taken in either case: the desk files under "nc", some readers say "NC",
    and only the Mac's disk takes the two for one (2026-12-25)."""
    ds = [os.path.join(ROOT, s, *rest) for s in dict.fromkeys((state, state.lower(), state.upper()))]
    return next((d for d in ds if os.path.isdir(d)), ds[0])
