#!/bin/zsh
# The pre-handoff check, by the name sessions' briefs use: audit/scripts/check_build.sh, the same arguments and env
# (the overview's notes-folder tools/prehandoff.sh was folded into it on 2026-11-25; that copy reads only a plain
# map3d_data.js, which the live site no longer has, so its judged checks found nothing and said nothing, 2026-12-02).
#   zsh /Users/mac/Fishing/tools/prehandoff.sh <label> <build root> [<patch> ...]
# Exit 0 pass, 1 a hard check failed, 2 usage, 3 hard checks pass but a judged check was NOT RUN.
exec zsh ${0:a:h:h}/audit/scripts/check_build.sh "$@"
