# pylint: disable=redefined-outer-name
# pylint: disable=unused-argument
"""Tor: the setting (system.settings.tor, changeTorSettings) and the onion addresses (the API's, a service's onionUrl)."""

import pytest

import selfprivacy_api.actions.tor as tor_actions
from selfprivacy_api.services import ServiceManager
from selfprivacy_api.utils import ReadUserData, WriteUserData

from tests.common import generate_system_query
from tests.test_graphql.common import assert_empty, assert_ok, get_data

API_ONION = "a" * 52 + "abcd.onion"
NEXTCLOUD_ONION = "b" * 52 + "efgh.onion"

API_TOR_SETTINGS_QUERY = """
settings {
    tor {
        enable
        onionAddress
    }
}
"""

API_SET_TOR_SETTINGS = """
mutation setTor($settings: TorSettingsInput!) {
    system {
        changeTorSettings(settings: $settings) {
            success
            message
            code
            enable
            onionAddress
        }
    }
}
"""


@pytest.fixture
def onion_dir(mocker, tmp_path):
    """Tor's onion folders as the server's configuration has them: the API's address made, Nextcloud's too."""
    for service_id, address in (
        ("selfprivacy-api", API_ONION),
        ("nextcloud", NEXTCLOUD_ONION),
    ):
        (tmp_path / service_id).mkdir()
        (tmp_path / service_id / "hostname").write_text(address + "\n")
    mocker.patch("selfprivacy_api.actions.tor.TOR_ONION_DIR", new=str(tmp_path))
    (tmp_path / "tor.service").write_text("")
    mocker.patch(
        "selfprivacy_api.actions.tor.TOR_UNIT", new=str(tmp_path / "tor.service")
    )
    return tmp_path


def api_tor_settings(client) -> dict:
    response = client.post(
        "/graphql", json={"query": generate_system_query([API_TOR_SETTINGS_QUERY])}
    )
    return get_data(response)["system"]["settings"]["tor"]


def api_set_tor(client, enable: bool):
    return client.post(
        "/graphql",
        json={
            "query": API_SET_TOR_SETTINGS,
            "variables": {"settings": {"enable": enable}},
        },
    )


def userdata_tor() -> dict:
    with ReadUserData() as data:
        return data.get("tor", {})


def test_tor_is_off_unless_switched_on(authorized_client, generic_userdata, onion_dir):
    assert userdata_tor() == {}
    assert api_tor_settings(authorized_client) == {
        "enable": False,
        "onionAddress": None,
    }


def test_switch_tor_on_and_off(authorized_client, generic_userdata, onion_dir):
    result = get_data(api_set_tor(authorized_client, True))["system"][
        "changeTorSettings"
    ]
    assert_ok(result)
    assert result["enable"] is True
    assert result["onionAddress"] == API_ONION
    assert userdata_tor() == {"enable": True}
    assert api_tor_settings(authorized_client) == {
        "enable": True,
        "onionAddress": API_ONION,
    }

    result = get_data(api_set_tor(authorized_client, False))["system"][
        "changeTorSettings"
    ]
    assert_ok(result)
    assert result == {**result, "enable": False, "onionAddress": None}
    assert userdata_tor() == {"enable": False}
    # the address is kept on the server for the next time, but not shown while Tor is off
    assert (onion_dir / "selfprivacy-api" / "hostname").exists()
    assert api_tor_settings(authorized_client) == {
        "enable": False,
        "onionAddress": None,
    }


def test_tor_on_before_tor_made_an_address(
    authorized_client, generic_userdata, mocker, tmp_path
):
    mocker.patch("selfprivacy_api.actions.tor.TOR_ONION_DIR", new=str(tmp_path))
    assert_ok(
        get_data(api_set_tor(authorized_client, True))["system"]["changeTorSettings"]
    )
    assert api_tor_settings(authorized_client) == {"enable": True, "onionAddress": None}


def test_no_address_while_the_running_system_has_no_tor(
    authorized_client, generic_userdata, onion_dir
):
    """Tor on in userdata.json and its address on disk, but the running system has no Tor (a configuration without the Tor
    module, another update channel: it drops the setting): no address — it would lead nowhere.
    """
    assert_ok(
        get_data(api_set_tor(authorized_client, True))["system"]["changeTorSettings"]
    )
    assert api_tor_settings(authorized_client)["onionAddress"] == API_ONION
    (onion_dir / "tor.service").unlink()
    assert api_tor_settings(authorized_client) == {"enable": True, "onionAddress": None}
    with WriteUserData() as data:
        data["modules"]["nextcloud"]["onion"] = True
    assert tor_actions.get_onion_address("nextcloud") is None


def test_not_an_onion_address_is_not_shown(
    authorized_client, generic_userdata, onion_dir
):
    (onion_dir / "selfprivacy-api" / "hostname").write_text("example.org\n")
    api_set_tor(authorized_client, True)
    assert api_tor_settings(authorized_client)["onionAddress"] is None


def test_tor_settings_need_the_token(client, generic_userdata, onion_dir):
    assert_empty(api_set_tor(client, True))
    assert userdata_tor() == {}


@pytest.mark.parametrize("onion_setting", [True, False, None])
def test_a_service_has_an_onion_address_only_with_its_onion_setting(
    generic_userdata, onion_dir, onion_setting
):
    """A service's onion address (its onionUrl): only while Tor is on and its own `onion` setting (modules.<id>.onion) is on."""
    tor_actions.set_tor_settings(enable=True)
    if onion_setting is not None:
        with WriteUserData() as data:
            data["modules"]["nextcloud"]["onion"] = onion_setting
    assert tor_actions.get_onion_address("nextcloud") == (
        NEXTCLOUD_ONION if onion_setting else None
    )

    tor_actions.set_tor_settings(enable=False)
    assert tor_actions.get_onion_address("nextcloud") is None


def test_the_api_has_an_onion_url_while_tor_is_on(generic_userdata, onion_dir):
    assert ServiceManager().get_onion_url() is None
    tor_actions.set_tor_settings(enable=True)
    assert ServiceManager().get_onion_url() == f"https://{API_ONION}"
