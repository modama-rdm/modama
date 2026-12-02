#!/bin/bash
# Both pulls are tried, and the exit code says whether one failed. An image that
# could not be pulled is not replaced: upprod.sh would then start the one already
# on this machine, or build it here if there is none.
failed=0
docker compose -f docker-compose.yml -f docker-compose.prod.yml pull || failed=1
docker pull ghcr.io/modama-rdm/ca:latest || failed=1
if [ "$failed" = 1 ]; then
    echo "At least one image could not be pulled, see above." >&2
fi
exit "$failed"
