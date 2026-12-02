#!/bin/zsh
# The test site back to plain main (no patches) on its maps: deploy.sh with no patches.
#   zsh tools/test_site/reset.sh
exec zsh ${0:a:h}/deploy.sh
