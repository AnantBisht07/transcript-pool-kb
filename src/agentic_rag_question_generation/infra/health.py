"""Connectivity probes for configured model providers."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from ..core.contracts import ProviderHealthReport, ProviderHealthStatus
from ..core.enums import HealthStatus, ProviderKind, ProviderMode
from ..core.settings import Settings, get_settings

_ACCEPTABLE_CONNECTIVITY_STATUS_CODES = frozenset({200, 201, 202, 204, 401, 403})


@dataclass(slots=True)
class HttpProviderHealthChecker:
    """Checks external provider reachability without invoking inference."""

    settings: Settings = field(default_factory=get_settings)
    opener: Callable[..., object] = field(default=urlopen, repr=False)

    def check_all(self) -> ProviderHealthReport:
        provider_mode = self.settings.resolved_provider_mode
        if provider_mode is ProviderMode.MOCK:
            return ProviderHealthReport(
                status=HealthStatus.OK,
                provider_mode=provider_mode,
                environment=self.settings.environment,
                providers=[
                    self._build_skipped_status(
                        provider=ProviderKind.GENERATION,
                        model_name=self.settings.generation_model_name,
                    ),
                    self._build_skipped_status(
                        provider=ProviderKind.EMBEDDING,
                        model_name=self.settings.embedding_model_name,
                    ),
                    self._build_skipped_status(
                        provider=ProviderKind.RERANKER,
                        model_name=self.settings.reranker_model_name,
                    ),
                ],
            )

        providers = [
            self._probe_provider(
                provider=ProviderKind.GENERATION,
                endpoint=self.settings.generation_provider_health_url,
                model_name=self.settings.generation_model_name,
            ),
            self._probe_provider(
                provider=ProviderKind.EMBEDDING,
                endpoint=self.settings.embedding_provider_health_url,
                model_name=self.settings.embedding_model_name,
            ),
            self._probe_provider(
                provider=ProviderKind.RERANKER,
                endpoint=self.settings.reranker_provider_health_url,
                model_name=self.settings.reranker_model_name,
            ),
        ]

        return ProviderHealthReport(
            status=(
                HealthStatus.OK
                if all(provider_status.healthy for provider_status in providers)
                else HealthStatus.DEGRADED
            ),
            provider_mode=provider_mode,
            environment=self.settings.environment,
            providers=providers,
        )

    def _build_skipped_status(
        self,
        *,
        provider: ProviderKind,
        model_name: str,
    ) -> ProviderHealthStatus:
        return ProviderHealthStatus(
            provider=provider,
            mode=ProviderMode.MOCK,
            status=HealthStatus.SKIPPED,
            healthy=True,
            model_name=model_name,
            detail="Skipped provider connectivity probe because mock mode is active.",
        )

    def _probe_provider(
        self,
        *,
        provider: ProviderKind,
        endpoint: str,
        model_name: str,
    ) -> ProviderHealthStatus:
        request = Request(
            endpoint,
            headers={"Accept": "application/json"},
            method="GET",
        )
        try:
            response = self.opener(
                request,
                timeout=self.settings.provider_health_timeout_seconds,
            )
        except HTTPError as exc:
            return self._status_from_http_error(
                provider=provider,
                endpoint=endpoint,
                model_name=model_name,
                error=exc,
            )
        except URLError as exc:
            reason = exc.reason if exc.reason else str(exc)
            return self._build_unhealthy_status(
                provider=provider,
                endpoint=endpoint,
                model_name=model_name,
                detail=f"Provider endpoint was unreachable: {reason}.",
            )
        except TimeoutError:
            return self._build_unhealthy_status(
                provider=provider,
                endpoint=endpoint,
                model_name=model_name,
                detail="Provider connectivity probe timed out.",
            )
        except OSError as exc:
            return self._build_unhealthy_status(
                provider=provider,
                endpoint=endpoint,
                model_name=model_name,
                detail=f"Provider connectivity probe failed: {exc}.",
            )

        with response:
            status_code = getattr(response, "status", None)
            if status_code is None and hasattr(response, "getcode"):
                status_code = response.getcode()

        if status_code in _ACCEPTABLE_CONNECTIVITY_STATUS_CODES:
            return ProviderHealthStatus(
                provider=provider,
                mode=ProviderMode.REAL,
                status=HealthStatus.OK,
                healthy=True,
                endpoint=endpoint,
                model_name=model_name,
                detail=f"Provider endpoint responded with HTTP {status_code}.",
            )

        return self._build_unhealthy_status(
            provider=provider,
            endpoint=endpoint,
            model_name=model_name,
            detail=f"Provider endpoint responded with unexpected HTTP {status_code}.",
        )

    @staticmethod
    def _status_from_http_error(
        *,
        provider: ProviderKind,
        endpoint: str,
        model_name: str,
        error: HTTPError,
    ) -> ProviderHealthStatus:
        if error.code in _ACCEPTABLE_CONNECTIVITY_STATUS_CODES:
            return ProviderHealthStatus(
                provider=provider,
                mode=ProviderMode.REAL,
                status=HealthStatus.OK,
                healthy=True,
                endpoint=endpoint,
                model_name=model_name,
                detail=f"Provider endpoint responded with HTTP {error.code}.",
            )

        return HttpProviderHealthChecker._build_unhealthy_status(
            provider=provider,
            endpoint=endpoint,
            model_name=model_name,
            detail=f"Provider endpoint responded with HTTP {error.code}.",
        )

    @staticmethod
    def _build_unhealthy_status(
        *,
        provider: ProviderKind,
        endpoint: str,
        model_name: str,
        detail: str,
    ) -> ProviderHealthStatus:
        return ProviderHealthStatus(
            provider=provider,
            mode=ProviderMode.REAL,
            status=HealthStatus.DEGRADED,
            healthy=False,
            endpoint=endpoint,
            model_name=model_name,
            detail=detail,
        )
