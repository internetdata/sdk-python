from http import HTTPStatus
from typing import Any
from urllib.parse import quote
from uuid import UUID

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.account_rc import AccountRc
from ...models.delivery_refusal import DeliveryRefusal
from ...models.delivery_test_result import DeliveryTestResult
from ...types import Response


def _get_kwargs(
    id: UUID,
) -> dict[str, Any]:

    _kwargs: dict[str, Any] = {
        "method": "post",
        "url": "/api/v1/iam/delivery/destinations/{id}/test".format(
            id=quote(str(id), safe=""),
        ),
    }

    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> AccountRc | DeliveryRefusal | DeliveryTestResult | None:
    if response.status_code == 200:
        response_200 = DeliveryTestResult.from_dict(response.json())

        return response_200

    if response.status_code == 401:
        response_401 = AccountRc.from_dict(response.json())

        return response_401

    if response.status_code == 403:
        response_403 = AccountRc.from_dict(response.json())

        return response_403

    if response.status_code == 404:
        response_404 = AccountRc.from_dict(response.json())

        return response_404

    if response.status_code == 429:
        response_429 = DeliveryRefusal.from_dict(response.json())

        return response_429

    if client.raise_on_unexpected_status:
        raise errors.UnexpectedStatus(response.status_code, response.content)
    else:
        return None


def _build_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> Response[AccountRc | DeliveryRefusal | DeliveryTestResult]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    id: UUID,
    *,
    client: AuthenticatedClient,
) -> Response[AccountRc | DeliveryRefusal | DeliveryTestResult]:
    """Test

     Checks the destination end to end. Storage has a small file written and deleted; a
    webhook receives a `database.test` event. Allow 90 seconds for a server that is slow
    to answer.

    The status is `200` whether or not the check passed: read `ok`, and `steps` for the
    one that failed. API keys and connected apps share 30 tests an hour per
    organization.

    Needs the `delivery.manage` scope. Give it to a key in the console as Manage
    database delivery, which asks for the same permission of you.

    Args:
        id (UUID):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AccountRc | DeliveryRefusal | DeliveryTestResult]
    """

    kwargs = _get_kwargs(
        id=id,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    id: UUID,
    *,
    client: AuthenticatedClient,
) -> AccountRc | DeliveryRefusal | DeliveryTestResult | None:
    """Test

     Checks the destination end to end. Storage has a small file written and deleted; a
    webhook receives a `database.test` event. Allow 90 seconds for a server that is slow
    to answer.

    The status is `200` whether or not the check passed: read `ok`, and `steps` for the
    one that failed. API keys and connected apps share 30 tests an hour per
    organization.

    Needs the `delivery.manage` scope. Give it to a key in the console as Manage
    database delivery, which asks for the same permission of you.

    Args:
        id (UUID):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AccountRc | DeliveryRefusal | DeliveryTestResult
    """

    return sync_detailed(
        id=id,
        client=client,
    ).parsed


async def asyncio_detailed(
    id: UUID,
    *,
    client: AuthenticatedClient,
) -> Response[AccountRc | DeliveryRefusal | DeliveryTestResult]:
    """Test

     Checks the destination end to end. Storage has a small file written and deleted; a
    webhook receives a `database.test` event. Allow 90 seconds for a server that is slow
    to answer.

    The status is `200` whether or not the check passed: read `ok`, and `steps` for the
    one that failed. API keys and connected apps share 30 tests an hour per
    organization.

    Needs the `delivery.manage` scope. Give it to a key in the console as Manage
    database delivery, which asks for the same permission of you.

    Args:
        id (UUID):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AccountRc | DeliveryRefusal | DeliveryTestResult]
    """

    kwargs = _get_kwargs(
        id=id,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    id: UUID,
    *,
    client: AuthenticatedClient,
) -> AccountRc | DeliveryRefusal | DeliveryTestResult | None:
    """Test

     Checks the destination end to end. Storage has a small file written and deleted; a
    webhook receives a `database.test` event. Allow 90 seconds for a server that is slow
    to answer.

    The status is `200` whether or not the check passed: read `ok`, and `steps` for the
    one that failed. API keys and connected apps share 30 tests an hour per
    organization.

    Needs the `delivery.manage` scope. Give it to a key in the console as Manage
    database delivery, which asks for the same permission of you.

    Args:
        id (UUID):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AccountRc | DeliveryRefusal | DeliveryTestResult
    """

    return (
        await asyncio_detailed(
            id=id,
            client=client,
        )
    ).parsed
