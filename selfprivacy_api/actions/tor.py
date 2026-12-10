"""Actions to manage Tor: whether the server is reachable over Tor too, and its onion addresses.

The server's configuration (selfprivacy-nixos-config, tor/tor.nix) gives the API an onion address of its own while Tor is on,
and each service whose `onion` setting is on one of its own. Tor makes each address at its first start, in
/var/lib/tor/onion/<service id>/hostname.

An address is shown only while the running system has Tor (its unit): a configuration without the Tor module (another update
channel) drops the `tor` setting, and the address Tor made earlier would then lead nowhere.
"""

import os
import re
from typing import Optional

from pydantic import BaseModel

from selfprivacy_api.utils import ReadUserData, WriteUserData

TOR_ONION_DIR = "/var/lib/tor/onion"
TOR_UNIT = "/etc/systemd/system/tor.service"
API_SERVICE_ID = "selfprivacy-api"

_ONION_ADDRESS = re.compile(r"^[a-z2-7]{56}\.onion$")


class UserdataTorSettings(BaseModel):
    """Settings for Tor."""

    enable: bool = False


def get_tor_settings() -> UserdataTorSettings:
    with ReadUserData() as data:
        return UserdataTorSettings(**data.get("tor", {}))


def set_tor_settings(enable: Optional[bool] = None) -> None:
    with WriteUserData() as data:
        if "tor" not in data:
            data["tor"] = {}
        if enable is not None:
            data["tor"]["enable"] = enable


def _read_onion_address(service_id: str) -> Optional[str]:
    try:
        with open(f"{TOR_ONION_DIR}/{service_id}/hostname", encoding="utf-8") as file:
            address = file.read().strip()
    except OSError:
        return None
    return address if _ONION_ADDRESS.match(address) else None


def get_onion_address(service_id: str = API_SERVICE_ID) -> Optional[str]:
    """The onion address of a service (by default the API's own): while Tor is on, the running system has it, the
    service's `onion` setting is on (the API always has one) and Tor has made the address. None otherwise.
    """
    if not os.path.exists(TOR_UNIT):
        return None
    with ReadUserData() as data:
        if not data.get("tor", {}).get("enable", False):
            return None
        if service_id != API_SERVICE_ID:
            module = data.get("modules", {}).get(service_id, {})
            if not module.get("onion", False):
                return None
    return _read_onion_address(service_id)
