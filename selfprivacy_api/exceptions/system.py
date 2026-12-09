import gettext
from typing import Any

from selfprivacy_api.exceptions import REPORT_IT_TO_SUPPORT_CHATS
from selfprivacy_api.exceptions.abstract_exception import (
    AbstractException,
    ErrorMessageTemplate,
)
from selfprivacy_api.utils.localization import (
    DEFAULT_LOCALE,
    TranslateSystemMessage as t,
    message_arg,
)

_ = gettext.gettext


class ShellException(AbstractException):
    """Shell command failed"""

    def __init__(
        self,
        command: str,
        output: Any,
        description: str,
        log: bool = True,
    ):
        self.command = command
        self.description = description
        self.output = str(output)

        super().__init__(log=log)

    def get_message_template(self) -> ErrorMessageTemplate:
        return (
            _(
                "Command execution failed.\n"
                "%(description)s\n"
                "%(REPORT_IT_TO_SUPPORT_CHATS)s\n"
                "Executed command: %(command)s\n"
                "Output: %(output)s"
            ),
            {
                "command": self.command,
                "description": self.description,
                "output": self.output,
                "REPORT_IT_TO_SUPPORT_CHATS": message_arg(REPORT_IT_TO_SUPPORT_CHATS),
            },
        )


class InvalidTimezone(AbstractException):
    """Invalid timezone"""

    def __init__(self, timezone: str, log: bool = True):
        self.timezone = timezone

        super().__init__(log=log)

    def get_error_message(self, locale: str = DEFAULT_LOCALE) -> str:
        return t.translate(
            text=_(
                "Invalid timezone: %(timezone)s\n"
                "Timezone not in pytz.all_timezones.\n"
                "List of available timezones:\n"
                "https://data.iana.org/time-zones/data/zone.tab"
            ),
            locale=locale,
        ) % {"timezone": self.timezone}


class FailedToFindResult(AbstractException):
    def __init__(
        self,
        regex_pattern: str,
        command: str,
        data: str,
        description: str,
        log: bool = True,
    ):
        self.regex_pattern = regex_pattern
        self.command = command
        self.data = data
        self.description = description

        super().__init__(log=log)

    def get_message_template(self) -> ErrorMessageTemplate:
        return (
            _(
                "%(description)s\n"
                "%(REPORT_IT_TO_SUPPORT_CHATS)s\n"
                "Command: %(command)s\n"
                "Used regex pattern: %(regex_pattern)s\n"
                "Data: %(data)s"
            ),
            {
                "description": self.description,
                "command": self.command,
                "regex_pattern": self.regex_pattern,
                "data": self.data,
                "REPORT_IT_TO_SUPPORT_CHATS": message_arg(REPORT_IT_TO_SUPPORT_CHATS),
            },
        )


class ProviderRequiresAdditionalSecret(AbstractException):
    def __init__(
        self,
        provider: str,
        log: bool = True,
    ):
        self.provider = provider

        super().__init__(log=log)

    def get_error_message(self, locale: str = DEFAULT_LOCALE) -> str:
        return t.translate(
            text=_(
                "The provider %(provider)s requires additional secrets, but they were not provided."
            ),
            locale=locale,
        ) % {"provider": self.provider}


class ProviderDoesNotUseProvidedSecret(AbstractException):
    def __init__(
        self,
        provider: str,
        log: bool = True,
    ):
        self.provider = provider

        super().__init__(log=log)

    def get_error_message(self, locale: str = DEFAULT_LOCALE) -> str:
        return t.translate(
            text=_(
                "The provider %(provider)s does not use the provided additional secrets."
            ),
            locale=locale,
        ) % {"provider": self.provider}


class UnknownUpdateChannel(AbstractException):
    """Unknown system update channel id"""

    def __init__(self, channel_id: str, log: bool = True):
        self.channel_id = channel_id

        super().__init__(log=log)

    def get_error_message(self, locale: str = DEFAULT_LOCALE) -> str:
        return t.translate(
            text=_("There is no update channel with id %(channel_id)s."),
            locale=locale,
        ) % {"channel_id": self.channel_id}
