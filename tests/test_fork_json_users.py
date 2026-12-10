"""Fork: a server without Kanidm (SELFPRIVACY_USERS=json, Manager's test VMs) answers the app's
Kanidm-only reads itself, and never asks Kanidm (which would reset the admin password with a
kanidmd that is not installed)."""

from unittest.mock import AsyncMock

import pytest

import selfprivacy_api.actions.kanidm_credential_type as credential_actions
import selfprivacy_api.actions.users as users_actions
import selfprivacy_api.migrations.migrate_users_from_json as users_migration
from selfprivacy_api.exceptions import ApiUsingWrongUserRepository
from selfprivacy_api.models.kanidm_credential_type import KanidmCredentialType
from selfprivacy_api.repositories.users.json_user_repository import JsonUserRepository
from selfprivacy_api.repositories.users.kanidm_user_repository import (
    KanidmUserRepository,
)
from tests.test_graphql.common import get_data


@pytest.fixture
def json_users(mocker):
    mocker.patch.object(credential_actions, "ACTIVE_USERS_PROVIDER", JsonUserRepository)
    mocker.patch.object(users_actions, "ACTIVE_USERS_PROVIDER", JsonUserRepository)
    mocker.patch.object(users_migration, "ACTIVE_USERS_PROVIDER", JsonUserRepository)


@pytest.fixture
def kanidm_query(mocker):
    return mocker.patch.object(
        credential_actions, "send_kanidm_query", new=AsyncMock(return_value=["mfa"])
    )


@pytest.mark.asyncio
async def test_json_minimum_credential_type_is_any_without_kanidm(
    json_users, kanidm_query
):
    assert (
        await credential_actions.get_kanidm_minimum_credential_type()
        == KanidmCredentialType.any
    )
    kanidm_query.assert_not_awaited()


@pytest.mark.asyncio
async def test_json_set_minimum_credential_type_any_is_a_no_op(
    json_users, kanidm_query
):
    await credential_actions.set_kanidm_minimum_credential_type(
        KanidmCredentialType.any
    )
    kanidm_query.assert_not_awaited()


@pytest.mark.asyncio
async def test_json_set_stricter_minimum_credential_type_is_refused(
    json_users, kanidm_query
):
    with pytest.raises(ApiUsingWrongUserRepository):
        await credential_actions.set_kanidm_minimum_credential_type(
            KanidmCredentialType.passkey
        )
    kanidm_query.assert_not_awaited()


@pytest.mark.asyncio
async def test_kanidm_minimum_credential_type_still_asks_kanidm(mocker, kanidm_query):
    mocker.patch.object(
        credential_actions, "ACTIVE_USERS_PROVIDER", KanidmUserRepository
    )
    assert (
        await credential_actions.get_kanidm_minimum_credential_type()
        == KanidmCredentialType.mfa
    )
    kanidm_query.assert_awaited_once()


@pytest.mark.asyncio
async def test_json_groups_are_empty(json_users):
    assert await users_actions.get_groups() == []


@pytest.mark.asyncio
async def test_kanidm_groups_still_come_from_kanidm(mocker):
    get_groups = mocker.patch.object(
        KanidmUserRepository, "get_groups", new=AsyncMock(return_value=[])
    )
    mocker.patch.object(users_actions, "ACTIVE_USERS_PROVIDER", KanidmUserRepository)
    await users_actions.get_groups()
    get_groups.assert_awaited_once()


def test_graphql_json_server_answers_without_kanidm(
    authorized_client, json_users, kanidm_query
):
    response = authorized_client.post(
        "/graphql",
        json={
            "query": "query { users { minimumCredentialType } groups { allGroups { name } } }"
        },
    )
    data = get_data(response)
    assert data["users"]["minimumCredentialType"] == "any"
    assert data["groups"]["allGroups"] == []
    kanidm_query.assert_not_awaited()


@pytest.mark.asyncio
async def test_json_users_are_not_migrated_to_kanidm(json_users, mocker):
    kanidm_users = mocker.patch.object(
        KanidmUserRepository, "get_users", new=AsyncMock(return_value=[])
    )
    assert await users_migration.MigrateUsersFromJson().is_migration_needed() is False
    kanidm_users.assert_not_awaited()


@pytest.mark.asyncio
async def test_kanidm_server_still_migrates_json_users(mocker, generic_userdata):
    mocker.patch.object(users_migration, "ACTIVE_USERS_PROVIDER", KanidmUserRepository)
    kanidm_users = mocker.patch.object(
        KanidmUserRepository, "get_users", new=AsyncMock(return_value=[])
    )
    assert await users_migration.MigrateUsersFromJson().is_migration_needed() is True
    kanidm_users.assert_awaited()
