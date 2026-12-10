import os

from selfprivacy_api.repositories.users.json_user_repository import JsonUserRepository
from selfprivacy_api.repositories.users.kanidm_user_repository import (
    KanidmUserRepository,
)

# Fork: a server without Kanidm (Manager's Tor-only VM and HTTPS test modules) keeps its users in
# userdata.json and says so with SELFPRIVACY_USERS=json in the API's environment. Every other server
# — upstream's own server configuration, which the installed server runs (dev-dashboard req 207) —
# keeps them in Kanidm, as upstream does.
USERS_ENV = "SELFPRIVACY_USERS"

ACTIVE_USERS_PROVIDER = (
    JsonUserRepository if os.environ.get(USERS_ENV) == "json" else KanidmUserRepository
)
