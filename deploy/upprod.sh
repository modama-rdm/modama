#!/bin/bash
# Stop at the first command that fails. The restart below makes the proxies read
# their new configuration, and nginx does not start when that names a service
# whose container does not exist. If `up` failed and the proxies were restarted
# all the same, the whole mgmt domain could be down, the APIs included. Stopped
# here, the version that was running keeps running.
set -e
docker compose -f docker-compose.yml -f docker-compose.prod.yml up --always-recreate-deps -d
docker compose -f docker-compose.yml -f docker-compose.prod.yml restart cloudproxy mgmtinterface-proxy
docker compose -f docker-compose.yml -f docker-compose.prod.yml logs -f --tail=100
