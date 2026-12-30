from http import HTTPStatus
from typing import Any
from urllib.parse import quote
from uuid import UUID

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.account_rc import AccountRc
from ...models.delivery_destination_result import DeliveryDestinationResult
from ...models.delivery_refusal import DeliveryRefusal
from ...models.delivery_update_request import DeliveryUpdateRequest
from ...types import Response


def _get_kwargs(
    id: UUID,
    *,
    body: DeliveryUpdateRequest,
) -> dict[str, Any]:
    headers: dict[str, Any] = {}

    _kwargs: dict[str, Any] = {
        "method": "put",
        "url": "/api/v1/iam/delivery/destinations/{id}".format(
            id=quote(str(id), safe=""),
        ),
    }

    _kwargs["json"] = body.to_dict()

    headers["Content-Type"] = "application/json"

    _kwargs["headers"] = headers
    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> AccountRc | DeliveryDestinationResult | DeliveryRefusal | None:
    if response.status_code == 200:
        response_200 = DeliveryDestinationResult.from_dict(response.json())

        return response_200

    if response.status_code == 400:
        response_400 = DeliveryRefusal.from_dict(response.json())

        return response_400

    if response.status_code == 401:
        response_401 = AccountRc.from_dict(response.json())

        return response_401

    if response.status_code == 403:
        response_403 = AccountRc.from_dict(response.json())

        return response_403

    if response.status_code == 404:
        response_404 = AccountRc.from_dict(response.json())

        return response_404

    if client.raise_on_unexpected_status:
        raise errors.UnexpectedStatus(response.status_code, response.content)
    else:
        return None


def _build_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> Response[AccountRc | DeliveryDestinationResult | DeliveryRefusal]:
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
    body: DeliveryUpdateRequest,
) -> Response[AccountRc | DeliveryDestinationResult | DeliveryRefusal]:
    """Update

     Updates a destination. Fields you leave out keep their values, but `config` replaces
    the whole of the old one.

    A new location or credential returns the destination to a draft, which delivers
    again after a passing Test and an Activate.

    Needs the `delivery.manage` scope. Give it to a key in the console as Manage
    database delivery, which asks for the same permission of you.

    Args:
        id (UUID):
        body (DeliveryUpdateRequest): The fields to change.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AccountRc | DeliveryDestinationResult | DeliveryRefusal]
    """

    kwargs = _get_kwargs(
        id=id,
        body=body,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    id: UUID,
    *,
    client: AuthenticatedClient,
    body: DeliveryUpdateRequest,
) -> AccountRc | DeliveryDestinationResult | DeliveryRefusal | None:
    """Update

     Updates a destination. Fields you leave out keep their values, but `config` replaces
    the whole of the old one.

    A new location or credential returns the destination to a draft, which delivers
    again after a passing Test and an Activate.

    Needs the `delivery.manage` scope. Give it to a key in the console as Manage
    database delivery, which asks for the same permission of you.

    Args:
        id (UUID):
        body (DeliveryUpdateRequest): The fields to change.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AccountRc | DeliveryDestinationResult | DeliveryRefusal
    """

    return sync_detailed(
        id=id,
        client=client,
        body=body,
    ).parsed


async def asyncio_detailed(
    id: UUID,
    *,
    client: AuthenticatedClient,
    body: DeliveryUpdateRequest,
) -> Response[AccountRc | DeliveryDestinationResult | DeliveryRefusal]:
    """Update

     Updates a destination. Fields you leave out keep their values, but `config` replaces
    the whole of the old one.

    A new location or credential returns the destination to a draft, which delivers
    again after a passing Test and an Activate.

    Needs the `delivery.manage` scope. Give it to a key in the console as Manage
    database delivery, which asks for the same permission of you.

    Args:
        id (UUID):
        body (DeliveryUpdateRequest): The fields to change.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AccountRc | DeliveryDestinationResult | DeliveryRefusal]
    """

    kwargs = _get_kwargs(
        id=id,
        body=body,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    id: UUID,
    *,
    client: AuthenticatedClient,
    body: DeliveryUpdateRequest,
) -> AccountRc | DeliveryDestinationResult | DeliveryRefusal | None:
    """Update

     Updates a destination. Fields you leave out keep their values, but `config` replaces
    the whole of the old one.

    A new location or credential returns the destination to a draft, which delivers
    again after a passing Test and an Activate.

    Needs the `delivery.manage` scope. Give it to a key in the console as Manage
    database delivery, which asks for the same permission of you.

    Args:
        id (UUID):
        body (DeliveryUpdateRequest): The fields to change.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AccountRc | DeliveryDestinationResult | DeliveryRefusal
    """

    return (
        await asyncio_detailed(
            id=id,
            client=client,
            body=body,
        )
    ).parsed
