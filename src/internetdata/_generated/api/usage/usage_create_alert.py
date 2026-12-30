from http import HTTPStatus
from typing import Any

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.account_rc import AccountRc
from ...models.usage_alert_create_request import UsageAlertCreateRequest
from ...models.usage_alert_result import UsageAlertResult
from ...models.usage_refusal import UsageRefusal
from ...types import Response


def _get_kwargs(
    *,
    body: UsageAlertCreateRequest,
) -> dict[str, Any]:
    headers: dict[str, Any] = {}

    _kwargs: dict[str, Any] = {
        "method": "post",
        "url": "/api/v1/iam/usage/alerts",
    }

    _kwargs["json"] = body.to_dict()

    headers["Content-Type"] = "application/json"

    _kwargs["headers"] = headers
    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> AccountRc | UsageAlertResult | UsageRefusal | None:
    if response.status_code == 201:
        response_201 = UsageAlertResult.from_dict(response.json())

        return response_201

    if response.status_code == 400:
        response_400 = UsageRefusal.from_dict(response.json())

        return response_400

    if response.status_code == 401:
        response_401 = AccountRc.from_dict(response.json())

        return response_401

    if response.status_code == 403:
        response_403 = AccountRc.from_dict(response.json())

        return response_403

    if response.status_code == 409:
        response_409 = UsageRefusal.from_dict(response.json())

        return response_409

    if client.raise_on_unexpected_status:
        raise errors.UnexpectedStatus(response.status_code, response.content)
    else:
        return None


def _build_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> Response[AccountRc | UsageAlertResult | UsageRefusal]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: AuthenticatedClient,
    body: UsageAlertCreateRequest,
) -> Response[AccountRc | UsageAlertResult | UsageRefusal]:
    """Create alert

     Creates a usage alert. A threshold above 100 applies to plans that allow usage beyond
    the quota.

    Requires the `alerts.manage` scope. A member with permission to change organization
    settings grants it to an API key as Manage usage alerts.

    Args:
        body (UsageAlertCreateRequest): The usage alert to create.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AccountRc | UsageAlertResult | UsageRefusal]
    """

    kwargs = _get_kwargs(
        body=body,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    *,
    client: AuthenticatedClient,
    body: UsageAlertCreateRequest,
) -> AccountRc | UsageAlertResult | UsageRefusal | None:
    """Create alert

     Creates a usage alert. A threshold above 100 applies to plans that allow usage beyond
    the quota.

    Requires the `alerts.manage` scope. A member with permission to change organization
    settings grants it to an API key as Manage usage alerts.

    Args:
        body (UsageAlertCreateRequest): The usage alert to create.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AccountRc | UsageAlertResult | UsageRefusal
    """

    return sync_detailed(
        client=client,
        body=body,
    ).parsed


async def asyncio_detailed(
    *,
    client: AuthenticatedClient,
    body: UsageAlertCreateRequest,
) -> Response[AccountRc | UsageAlertResult | UsageRefusal]:
    """Create alert

     Creates a usage alert. A threshold above 100 applies to plans that allow usage beyond
    the quota.

    Requires the `alerts.manage` scope. A member with permission to change organization
    settings grants it to an API key as Manage usage alerts.

    Args:
        body (UsageAlertCreateRequest): The usage alert to create.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AccountRc | UsageAlertResult | UsageRefusal]
    """

    kwargs = _get_kwargs(
        body=body,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: AuthenticatedClient,
    body: UsageAlertCreateRequest,
) -> AccountRc | UsageAlertResult | UsageRefusal | None:
    """Create alert

     Creates a usage alert. A threshold above 100 applies to plans that allow usage beyond
    the quota.

    Requires the `alerts.manage` scope. A member with permission to change organization
    settings grants it to an API key as Manage usage alerts.

    Args:
        body (UsageAlertCreateRequest): The usage alert to create.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AccountRc | UsageAlertResult | UsageRefusal
    """

    return (
        await asyncio_detailed(
            client=client,
            body=body,
        )
    ).parsed
