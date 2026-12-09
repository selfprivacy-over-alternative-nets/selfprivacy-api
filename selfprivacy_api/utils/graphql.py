import gettext
import logging
from typing import Any

from selfprivacy_api.exceptions.abstract_exception import AbstractException
from selfprivacy_api.graphql.mutations.mutation_interface import (
    GenericJobMutationReturn,
    GenericMutationReturn,
)
from selfprivacy_api.utils import pretty_error
from selfprivacy_api.utils.localization import TranslateSystemMessage as t

_ = gettext.gettext
logger = logging.getLogger(__name__)


def mutation_error_fields(
    error: Exception, locale: str, *, expose_traceback: bool = True
) -> dict[str, Any]:
    if isinstance(error, AbstractException):
        return {
            "success": False,
            "message": error.get_error_message(locale=locale),
            "code": error.code,
        }
    if expose_traceback:
        message = pretty_error(error)
    else:
        logger.error("Unexpected GraphQL mutation error", exc_info=error)
        message = t.translate(
            text=_("An internal server error occurred."),
            locale=locale,
        )
    return {"success": False, "message": message, "code": 500}


def generic_mutation_error(error: Exception, locale: str) -> GenericMutationReturn:
    return GenericMutationReturn(**mutation_error_fields(error, locale))


def generic_job_mutation_error(
    error: Exception, locale: str
) -> GenericJobMutationReturn:
    return GenericJobMutationReturn(**mutation_error_fields(error, locale))
