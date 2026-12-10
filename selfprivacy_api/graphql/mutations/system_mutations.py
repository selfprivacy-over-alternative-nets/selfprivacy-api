"""System management mutations"""

# pylint: disable=too-few-public-methods

import gettext
from typing import Optional

import strawberry
from opentelemetry import trace
from strawberry.types import Info

import selfprivacy_api.actions.otel as otel_actions
import selfprivacy_api.actions.ssh as ssh_actions
import selfprivacy_api.actions.system as system_actions
import selfprivacy_api.actions.tor as tor_actions
from selfprivacy_api.actions.system import set_dns_provider
from selfprivacy_api.exceptions.abstract_exception import AbstractException
from selfprivacy_api.exceptions.system import ShellException
from selfprivacy_api.graphql import IsAuthenticated
from selfprivacy_api.graphql.common_types.jobs import job_to_api_job, translate_job
from selfprivacy_api.graphql.mutations.mutation_interface import (
    GenericJobMutationReturn,
    GenericMutationReturn,
    MutationReturnInterface,
)
from selfprivacy_api.graphql.queries.providers import DnsProvider
from selfprivacy_api.graphql.queries.system import (
    OpenTelemetrySettings,
    open_telemetry_settings_to_graphql,
)
from selfprivacy_api.jobs.nix_collect_garbage import start_nix_collect_garbage
from selfprivacy_api.utils.graphql import (
    generic_job_mutation_error,
    generic_mutation_error,
)
from selfprivacy_api.utils.localization import (
    TranslateSystemMessage as t,
    get_locale,
)

tracer = trace.get_tracer(__name__)
_ = gettext.gettext


@strawberry.type
class TimezoneMutationReturn(MutationReturnInterface):
    """Return type of the timezone mutation, contains timezone"""

    timezone: str | None


@strawberry.type
class AutoUpgradeSettingsMutationReturn(MutationReturnInterface):
    """Return type autoUpgrade Settings"""

    enable_auto_upgrade: bool
    allow_reboot: bool


@strawberry.type
class SSHSettingsMutationReturn(MutationReturnInterface):
    """A return type for after changing SSH settings"""

    enable: bool
    password_authentication: bool


@strawberry.type
class TorSettingsMutationReturn(MutationReturnInterface):
    """A return type for after changing Tor settings"""

    enable: bool
    onion_address: Optional[str]


@strawberry.type
class OpenTelemetrySettingsMutationReturn(MutationReturnInterface):
    """Result of an OpenTelemetry settings change."""

    settings: OpenTelemetrySettings


@strawberry.input
class SSHSettingsInput:
    """Input type for SSH settings"""

    enable: bool
    password_authentication: bool | None = None


@strawberry.input
class TorSettingsInput:
    """Input type for Tor settings"""

    enable: bool


@strawberry.input
class SetDnsProviderInput:
    """Input type to set the provider"""

    provider: DnsProvider
    token: str
    token_id: str | None = None
    url: str | None = None
    tenant: str | None = None
    secondary_token: str | None = None


@strawberry.input
class AutoUpgradeSettingsInput:
    """Input type for auto upgrade settings"""

    enable_auto_upgrade: bool | None = None
    allow_reboot: bool | None = None


@strawberry.input
class OpenTelemetryHeaderInput:
    """OpenTelemetry header update."""

    name: str
    value: str | None


@strawberry.input
class OpenTelemetrySettingsInput:
    """Complete OpenTelemetry settings and optional header updates."""

    enable: bool
    endpoint: str | None
    upload_system_logs: bool
    upload_system_metrics: bool
    headers: list[OpenTelemetryHeaderInput] | None = None


@strawberry.type
class SystemMutations:
    """Mutations related to system settings"""

    @strawberry.mutation(permission_classes=[IsAuthenticated])
    def change_timezone(self, timezone: str, info: Info) -> TimezoneMutationReturn:
        """Change the timezone of the server. Timezone is a tzdatabase name."""
        locale = get_locale(info=info)

        with tracer.start_as_current_span(
            "change_timezone_mutation",
            attributes={
                "timezone": timezone,
            },
        ):
            try:
                system_actions.change_timezone(timezone)
            except system_actions.InvalidTimezone as e:
                return TimezoneMutationReturn(
                    success=False,
                    message=str(e),
                    code=400,
                    timezone=None,
                )
            return TimezoneMutationReturn(
                success=True,
                message=t.translate(text=_("Timezone changed"), locale=locale),
                code=200,
                timezone=timezone,
            )

    @strawberry.mutation(permission_classes=[IsAuthenticated])
    def change_auto_upgrade_settings(
        self, settings: AutoUpgradeSettingsInput, info: Info
    ) -> AutoUpgradeSettingsMutationReturn:
        """Change auto upgrade settings of the server."""
        locale = get_locale(info=info)

        with tracer.start_as_current_span(
            "change_auto_upgrade_settings_mutation",
            attributes={
                "enableAutoUpgrade": str(settings.enable_auto_upgrade),
                "allowReboot": str(settings.allow_reboot),
            },
        ):
            system_actions.set_auto_upgrade_settings(
                settings.enable_auto_upgrade, settings.allow_reboot
            )

            new_settings = system_actions.get_auto_upgrade_settings()

            return AutoUpgradeSettingsMutationReturn(
                success=True,
                message=t.translate(
                    text=_("Auto-upgrade settings changed"), locale=locale
                ),
                code=200,
                enable_auto_upgrade=new_settings.enable,
                allow_reboot=new_settings.allowReboot,
            )

    @strawberry.mutation(permission_classes=[IsAuthenticated])
    def change_open_telemetry_settings(
        self, settings: OpenTelemetrySettingsInput, info: Info
    ) -> OpenTelemetrySettingsMutationReturn:
        """Change the server OpenTelemetry settings."""
        locale = get_locale(info=info)

        with tracer.start_as_current_span(
            "change_open_telemetry_settings_mutation",
            attributes={
                "enable": settings.enable,
                "upload_system_logs": settings.upload_system_logs,
                "upload_system_metrics": settings.upload_system_metrics,
            },
        ):
            try:
                new_settings = otel_actions.set_open_telemetry_settings(
                    enable=settings.enable,
                    endpoint=settings.endpoint,
                    upload_system_logs=settings.upload_system_logs,
                    upload_system_metrics=settings.upload_system_metrics,
                    header_updates=[
                        (header.name, header.value) for header in settings.headers or []
                    ],
                )
            except ValueError as error:
                return OpenTelemetrySettingsMutationReturn(
                    success=False,
                    message=str(error),
                    code=400,
                    settings=open_telemetry_settings_to_graphql(
                        otel_actions.get_open_telemetry_settings()
                    ),
                )

            return OpenTelemetrySettingsMutationReturn(
                success=True,
                message=t.translate(
                    text=_("OpenTelemetry settings changed"), locale=locale
                ),
                code=200,
                settings=open_telemetry_settings_to_graphql(new_settings),
            )

    @strawberry.mutation(permission_classes=[IsAuthenticated])
    def change_ssh_settings(
        self, settings: SSHSettingsInput, info: Info
    ) -> SSHSettingsMutationReturn:
        """Change ssh settings of the server."""
        locale = get_locale(info=info)

        with tracer.start_as_current_span(
            "change_ssh_settings_mutation",
            attributes={
                "enable": str(settings.enable),
                "password_authentication": str(settings.password_authentication),
            },
        ):
            ssh_actions.set_ssh_settings(
                enable=settings.enable,
            )

            new_settings = ssh_actions.get_ssh_settings()

            return SSHSettingsMutationReturn(
                success=True,
                message=t.translate(text=_("SSH settings changed"), locale=locale),
                code=200,
                enable=new_settings.enable,
                password_authentication=new_settings.passwordAuthentication,
            )

    @strawberry.mutation(permission_classes=[IsAuthenticated])
    def change_tor_settings(
        self, settings: TorSettingsInput, info: Info
    ) -> TorSettingsMutationReturn:
        """Make the server reachable over Tor too, or not. Takes effect with the next system rebuild."""
        locale = get_locale(info=info)

        with tracer.start_as_current_span(
            "change_tor_settings_mutation",
            attributes={"enable": str(settings.enable)},
        ):
            tor_actions.set_tor_settings(enable=settings.enable)

            return TorSettingsMutationReturn(
                success=True,
                message=t.translate(text=_("Tor settings changed"), locale=locale),
                code=200,
                enable=tor_actions.get_tor_settings().enable,
                onion_address=tor_actions.get_onion_address(),
            )

    @strawberry.mutation(permission_classes=[IsAuthenticated])
    def run_system_rebuild(self, info: Info) -> GenericJobMutationReturn:
        locale = get_locale(info=info)

        with tracer.start_as_current_span("run_system_rebuild"):
            try:
                job = system_actions.rebuild_system()
                return GenericJobMutationReturn(
                    success=True,
                    message=t.translate(
                        text=_("Starting system rebuild"), locale=locale
                    ),
                    code=200,
                    job=translate_job(job=job_to_api_job(job), locale=locale),
                )
            except Exception as error:
                return generic_job_mutation_error(error, locale)

    @strawberry.mutation(permission_classes=[IsAuthenticated])
    async def run_system_rollback(self, info: Info) -> GenericMutationReturn:
        locale = get_locale(info=info)

        with tracer.start_as_current_span("run_system_rollback"):
            try:
                await system_actions.rollback_system()
                return GenericMutationReturn(
                    success=True,
                    message="Starting system rollback",
                    code=200,
                )
            except Exception as error:
                return generic_mutation_error(error, locale)

    @strawberry.mutation(permission_classes=[IsAuthenticated])
    def run_system_upgrade(self, info: Info) -> GenericJobMutationReturn:
        locale = get_locale(info=info)

        with tracer.start_as_current_span("run_system_upgrade"):
            try:
                job = system_actions.upgrade_system()
                return GenericJobMutationReturn(
                    success=True,
                    message=t.translate(
                        text=_("Starting system upgrade"), locale=locale
                    ),
                    code=200,
                    job=translate_job(job=job_to_api_job(job), locale=locale),
                )
            except Exception as error:
                return generic_job_mutation_error(error, locale)

    @strawberry.mutation(permission_classes=[IsAuthenticated])
    async def reboot_system(self, info: Info) -> GenericMutationReturn:
        locale = get_locale(info=info)

        try:
            await system_actions.reboot_system()
            return GenericMutationReturn(
                success=True,
                message=t.translate(text=_("System reboot has started"), locale=locale),
                code=200,
            )
        except Exception as error:
            return generic_mutation_error(error, locale)

    @strawberry.mutation(permission_classes=[IsAuthenticated])
    def pull_repository_changes(self, info: Info) -> GenericMutationReturn:
        locale = get_locale(info=info)
        return GenericMutationReturn(
            success=False,
            message=t.translate(
                text=_("There is no repository to pull changes from."), locale=locale
            ),
            code=400,
        )

    @strawberry.mutation(permission_classes=[IsAuthenticated])
    def nix_collect_garbage(self, info: Info) -> GenericJobMutationReturn:
        locale = get_locale(info=info)

        with tracer.start_as_current_span("nix_collect_garbage_mutation"):
            job = start_nix_collect_garbage()

            return GenericJobMutationReturn(
                success=True,
                code=200,
                message=t.translate(
                    text=_("Garbage collector started..."), locale=locale
                ),
                job=translate_job(job=job_to_api_job(job), locale=locale),
            )

    @strawberry.mutation(permission_classes=[IsAuthenticated])
    def set_dns_provider(
        self, input: SetDnsProviderInput, info: Info
    ) -> GenericMutationReturn:
        locale = get_locale(info=info)

        with tracer.start_as_current_span(
            "set_dns_provider_mutation",
            attributes={
                "provider": input.provider.value,
            },
        ):
            try:
                set_dns_provider(
                    provider=input.provider,
                    token=input.token,
                    token_id=input.token_id,
                    url=input.url,
                    tenant=input.tenant,
                    secondary_token=input.secondary_token,
                )
                return GenericMutationReturn(
                    success=True,
                    code=200,
                    message=t.translate(text=_("Provider set"), locale=locale),
                )
            except Exception as error:
                return generic_mutation_error(error, locale)

    @strawberry.mutation(permission_classes=[IsAuthenticated])
    async def set_update_channel(
        self, channel_id: str, info: Info
    ) -> GenericMutationReturn:
        locale = get_locale(info=info)

        with tracer.start_as_current_span(
            "set_system_update_channel",
            attributes={
                "channel_id": channel_id,
            },
        ):
            try:
                await system_actions.set_system_update_channel(channel_id)
                return GenericMutationReturn(
                    success=True,
                    code=200,
                    message=t.translate(
                        text=_("System update channel updated"), locale=locale
                    ),
                )
            except Exception as error:
                return generic_mutation_error(error, locale)
