import gettext

from selfprivacy_api.exceptions import ApiUsingWrongUserRepository
from selfprivacy_api.exceptions.kanidm import KanidmQueryError
from selfprivacy_api.models.kanidm_credential_type import KanidmCredentialType
from selfprivacy_api.repositories.users import ACTIVE_USERS_PROVIDER
from selfprivacy_api.repositories.users.json_user_repository import JsonUserRepository
from selfprivacy_api.utils.kanidm import (
    send_kanidm_query,
    validate_kanidm_response_type,
)

_ = gettext.gettext


FAILED_TO_KANIDM_GET_MINIMUM_CREDENTIAL_TYPE = _(
    'Error while trying to get the Kanidm minimum credential type: Kanidm did not return a valid "credential_type_minimum" value for the group idm_all_persons.'
)


async def get_kanidm_minimum_credential_type() -> KanidmCredentialType:
    # Fork: a server without Kanidm (SELFPRIVACY_USERS=json: Manager's test VMs) keeps passwords only, so there is no
    # minimum. Asking Kanidm there would reset its admin password with a kanidmd that is not installed.
    if ACTIVE_USERS_PROVIDER == JsonUserRepository:
        return KanidmCredentialType.any

    endpoint = "group/idm_all_persons/_attr/credential_type_minimum"
    method = "GET"

    credential_type_data = await send_kanidm_query(
        endpoint=endpoint,
        method=method,
    )

    validate_kanidm_response_type(
        endpoint=endpoint,
        method=method,
        data_type="list",
        response_data=credential_type_data,
    )

    try:
        return KanidmCredentialType(credential_type_data[0])
    except (IndexError, ValueError) as error:
        raise KanidmQueryError(
            endpoint=endpoint,
            method=method,
            description=FAILED_TO_KANIDM_GET_MINIMUM_CREDENTIAL_TYPE,
            error_text=error,
        )


async def set_kanidm_minimum_credential_type(
    minimum_credential_type: KanidmCredentialType,
) -> None:
    # Fork: without Kanidm (SELFPRIVACY_USERS=json) "any" is already so; a stricter minimum needs Kanidm.
    if ACTIVE_USERS_PROVIDER == JsonUserRepository:
        if minimum_credential_type == KanidmCredentialType.any:
            return
        raise ApiUsingWrongUserRepository

    endpoint = "group/idm_all_persons/_attr/credential_type_minimum"
    method = "PUT"

    await send_kanidm_query(
        endpoint=endpoint,
        method=method,
        data=[minimum_credential_type.value],
    )
