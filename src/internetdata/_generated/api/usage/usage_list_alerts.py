from http import HTTPStatus
from typing import Any

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.account_rc import AccountRc
from ...models.usage_alert_list import UsageAlertList
from ...types import Response


def _get_kwargs() -> dict[str, Any]:

    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/api/v1/iam/usage/alerts",
    }

    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> AccountRc | UsageAlertList | None:
    if response.status_code == 200:
        response_200 = UsageAlertList.from_dict(response.json())

        return response_200

    if response.status_code == 401:
        response_401 = AccountRc.from_dict(response.json())

        return response_401

    if response.status_code == 403:
        response_403 = AccountRc.from_dict(response.json())

        return response_403

    if client.raise_on_unexpected_status:
        raise errors.UnexpectedStatus(response.status_code, response.content)
    else:
        return None


def _build_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> Response[AccountRc | UsageAlertList]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: AuthenticatedClient,
) -> Response[AccountRc | UsageAlertList]:
    """List alerts

     Returns the organization's usage alerts. A usage alert emails the members of the
    organization when usage since the quota last reset, which is `window_start` in
    `https://api.internetdata.io/api/v1/entitlement`, reaches a percentage of the quota. Each
    member can turn the emails off. New organizations have alerts at 70% and 100%.

    Requires the `usage.read` scope or the `alerts.manage` scope.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AccountRc | UsageAlertList]
    """

    kwargs = _get_kwargs()

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    *,
    client: AuthenticatedClient,
) -> AccountRc | UsageAlertList | None:
    """List alerts

     Returns the organization's usage alerts. A usage alert emails the members of the
    organization when usage since the quota last reset, which is `window_start` in
    `https://api.internetdata.io/api/v1/entitlement`, reaches a percentage of the quota. Each
    member can turn the emails off. New organizations have alerts at 70% and 100%.

    Requires the `usage.read` scope or the `alerts.manage` scope.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AccountRc | UsageAlertList
    """

    return sync_detailed(
        client=client,
    ).parsed


async def asyncio_detailed(
    *,
    client: AuthenticatedClient,
) -> Response[AccountRc | UsageAlertList]:
    """List alerts

     Returns the organization's usage alerts. A usage alert emails the members of the
    organization when usage since the quota last reset, which is `window_start` in
    `https://api.internetdata.io/api/v1/entitlement`, reaches a percentage of the quota. Each
    member can turn the emails off. New organizations have alerts at 70% and 100%.

    Requires the `usage.read` scope or the `alerts.manage` scope.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AccountRc | UsageAlertList]
    """

    kwargs = _get_kwargs()

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: AuthenticatedClient,
) -> AccountRc | UsageAlertList | None:
    """List alerts

     Returns the organization's usage alerts. A usage alert emails the members of the
    organization when usage since the quota last reset, which is `window_start` in
    `https://api.internetdata.io/api/v1/entitlement`, reaches a percentage of the quota. Each
    member can turn the emails off. New organizations have alerts at 70% and 100%.

    Requires the `usage.read` scope or the `alerts.manage` scope.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AccountRc | UsageAlertList
    """

    return (
        await asyncio_detailed(
            client=client,
        )
    ).parsed
