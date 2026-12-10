"""Service links for a server whose domain IS its onion address: the Tor-only server of this fork's test VM (Manager's
backend/build-and-run.sh, nixos/selfprivacy-tor-core.nix), one address with every service at a path of it.

A server with a domain of its own gives each service an onion address of its own instead, while Tor is on
(actions/tor.py, Service.get_onion_url): there these paths are not used.
"""

TOR_SERVICE_PATHS: dict[str, str] = {
    "nextcloud": "/nextcloud/",
    "gitea": "/git/",
    "jitsi-meet": "/jitsi/",
    "matrix": "/_matrix/",
    "monitoring": "/prometheus/",
    "selfprivacy-api": "/api/",
}
