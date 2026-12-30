from http import HTTPStatus
from typing import Any
from urllib.parse import quote
from uuid import UUID

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.account_rc import AccountRc
from ...models.delivery_refusal import DeliveryRefusal
from ...models.delivery_webhook_attempts import DeliveryWebhookAttempts
from ...types import UNSET, Response, Unset


def _get_kwargs(
    id: UUID,
    *,
    limit: int | Unset = 50,
    iterator: str | Unset = UNSET,
) -> dict[str, Any]:

    params: dict[str, Any] = {}

    params["limit"] = limit

    params["iterator"] = iterator

    params = {k: v for k, v in params.items() if v is not UNSET and v is not None}

    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/api/v1/iam/delivery/destinations/{id}/webhook-attempts".format(
            id=quote(str(id), safe=""),
        ),
        "params": params,
    }

    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> AccountRc | DeliveryRefusal | DeliveryWebhookAttempts | None:
    if response.status_code == 200:
        response_200 = DeliveryWebhookAttempts.from_dict(response.json())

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

    if response.status_code == 409:
        response_409 = DeliveryRefusal.from_dict(response.json())

        return response_409

    if client.raise_on_unexpected_status:
        raise errors.UnexpectedStatus(response.status_code, response.content)
    else:
        return None


def _build_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> Response[AccountRc | DeliveryRefusal | DeliveryWebhookAttempts]:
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
    limit: int | Unset = 50,
    iterator: str | Unset = UNSET,
) -> Response[AccountRc | DeliveryRefusal | DeliveryWebhookAttempts]:
    """Webhook attempts

     Returns the events sent to a webhook with the response each one got.

    Needs the `delivery.manage` scope. Give it to a key in the console as Manage
    database delivery, which asks for the same permission of you.

    Args:
        id (UUID):
        limit (int | Unset):  Default: 50.
        iterator (str | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AccountRc | DeliveryRefusal | DeliveryWebhookAttempts]
    """

    kwargs = _get_kwargs(
        id=id,
        limit=limit,
        iterator=iterator,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    id: UUID,
    *,
    client: AuthenticatedClient,
    limit: int | Unset = 50,
    iterator: str | Unset = UNSET,
) -> AccountRc | DeliveryRefusal | DeliveryWebhookAttempts | None:
    """Webhook attempts

     Returns the events sent to a webhook with the response each one got.

    Needs the `delivery.manage` scope. Give it to a key in the console as Manage
    database delivery, which asks for the same permission of you.

    Args:
        id (UUID):
        limit (int | Unset):  Default: 50.
        iterator (str | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AccountRc | DeliveryRefusal | DeliveryWebhookAttempts
    """

    return sync_detailed(
        id=id,
        client=client,
        limit=limit,
        iterator=iterator,
    ).parsed


async def asyncio_detailed(
    id: UUID,
    *,
    client: AuthenticatedClient,
    limit: int | Unset = 50,
    iterator: str | Unset = UNSET,
) -> Response[AccountRc | DeliveryRefusal | DeliveryWebhookAttempts]:
    """Webhook attempts

     Returns the events sent to a webhook with the response each one got.

    Needs the `delivery.manage` scope. Give it to a key in the console as Manage
    database delivery, which asks for the same permission of you.

    Args:
        id (UUID):
        limit (int | Unset):  Default: 50.
        iterator (str | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AccountRc | DeliveryRefusal | DeliveryWebhookAttempts]
    """

    kwargs = _get_kwargs(
        id=id,
        limit=limit,
        iterator=iterator,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    id: UUID,
    *,
    client: AuthenticatedClient,
    limit: int | Unset = 50,
    iterator: str | Unset = UNSET,
) -> AccountRc | DeliveryRefusal | DeliveryWebhookAttempts | None:
    """Webhook attempts

     Returns the events sent to a webhook with the response each one got.

    Needs the `delivery.manage` scope. Give it to a key in the console as Manage
    database delivery, which asks for the same permission of you.

    Args:
        id (UUID):
        limit (int | Unset):  Default: 50.
        iterator (str | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AccountRc | DeliveryRefusal | DeliveryWebhookAttempts
    """

    return (
        await asyncio_detailed(
            id=id,
            client=client,
            limit=limit,
            iterator=iterator,
        )
    ).parsed
