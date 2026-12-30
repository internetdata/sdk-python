from http import HTTPStatus
from typing import Any

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.account_rc import AccountRc
from ...models.billing_plans import BillingPlans
from ...models.usage_refusal import UsageRefusal
from ...types import Response


def _get_kwargs() -> dict[str, Any]:

    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/api/v1/iam/billing/plans",
    }

    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> AccountRc | BillingPlans | UsageRefusal | None:
    if response.status_code == 200:
        response_200 = BillingPlans.from_dict(response.json())

        return response_200

    if response.status_code == 400:
        response_400 = UsageRefusal.from_dict(response.json())

        return response_400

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
) -> Response[AccountRc | BillingPlans | UsageRefusal]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: AuthenticatedClient,
) -> Response[AccountRc | BillingPlans | UsageRefusal]:
    """Plans

     Returns the plans on sale with their prices, the plan the organization is on, and a payment
    link for each price.

    A payment link opens the console, where a member with permission to manage billing signs in,
    reviews the charge and pays. It is bound to the organization of the credential. No request to
    this API makes a payment.

    Any active API key can make this request, whatever its scopes. An OAuth token requires the
    `org.read` scope.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AccountRc | BillingPlans | UsageRefusal]
    """

    kwargs = _get_kwargs()

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    *,
    client: AuthenticatedClient,
) -> AccountRc | BillingPlans | UsageRefusal | None:
    """Plans

     Returns the plans on sale with their prices, the plan the organization is on, and a payment
    link for each price.

    A payment link opens the console, where a member with permission to manage billing signs in,
    reviews the charge and pays. It is bound to the organization of the credential. No request to
    this API makes a payment.

    Any active API key can make this request, whatever its scopes. An OAuth token requires the
    `org.read` scope.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AccountRc | BillingPlans | UsageRefusal
    """

    return sync_detailed(
        client=client,
    ).parsed


async def asyncio_detailed(
    *,
    client: AuthenticatedClient,
) -> Response[AccountRc | BillingPlans | UsageRefusal]:
    """Plans

     Returns the plans on sale with their prices, the plan the organization is on, and a payment
    link for each price.

    A payment link opens the console, where a member with permission to manage billing signs in,
    reviews the charge and pays. It is bound to the organization of the credential. No request to
    this API makes a payment.

    Any active API key can make this request, whatever its scopes. An OAuth token requires the
    `org.read` scope.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AccountRc | BillingPlans | UsageRefusal]
    """

    kwargs = _get_kwargs()

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: AuthenticatedClient,
) -> AccountRc | BillingPlans | UsageRefusal | None:
    """Plans

     Returns the plans on sale with their prices, the plan the organization is on, and a payment
    link for each price.

    A payment link opens the console, where a member with permission to manage billing signs in,
    reviews the charge and pays. It is bound to the organization of the credential. No request to
    this API makes a payment.

    Any active API key can make this request, whatever its scopes. An OAuth token requires the
    `org.read` scope.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AccountRc | BillingPlans | UsageRefusal
    """

    return (
        await asyncio_detailed(
            client=client,
        )
    ).parsed
