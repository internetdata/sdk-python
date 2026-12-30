from http import HTTPStatus
from typing import Any
from urllib.parse import quote
from uuid import UUID

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.account_rc import AccountRc
from ...models.delivery_refusal import DeliveryRefusal
from ...types import Response


def _get_kwargs(
    id: UUID,
    msg_id: str,
) -> dict[str, Any]:

    _kwargs: dict[str, Any] = {
        "method": "post",
        "url": "/api/v1/iam/delivery/destinations/{id}/webhook-attempts/{msg_id}/resend".format(
            id=quote(str(id), safe=""),
            msg_id=quote(str(msg_id), safe=""),
        ),
    }

    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> AccountRc | DeliveryRefusal | None:
    if response.status_code == 200:
        response_200 = AccountRc.from_dict(response.json())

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

    if response.status_code == 409:
        response_409 = DeliveryRefusal.from_dict(response.json())

        return response_409

    if client.raise_on_unexpected_status:
        raise errors.UnexpectedStatus(response.status_code, response.content)
    else:
        return None


def _build_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> Response[AccountRc | DeliveryRefusal]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    id: UUID,
    msg_id: str,
    *,
    client: AuthenticatedClient,
) -> Response[AccountRc | DeliveryRefusal]:
    """Resend

     Sends a webhook event again.

    Needs the `delivery.manage` scope. Give it to a key in the console as Manage
    database delivery, which asks for the same permission of you.

    Args:
        id (UUID):
        msg_id (str):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AccountRc | DeliveryRefusal]
    """

    kwargs = _get_kwargs(
        id=id,
        msg_id=msg_id,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    id: UUID,
    msg_id: str,
    *,
    client: AuthenticatedClient,
) -> AccountRc | DeliveryRefusal | None:
    """Resend

     Sends a webhook event again.

    Needs the `delivery.manage` scope. Give it to a key in the console as Manage
    database delivery, which asks for the same permission of you.

    Args:
        id (UUID):
        msg_id (str):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AccountRc | DeliveryRefusal
    """

    return sync_detailed(
        id=id,
        msg_id=msg_id,
        client=client,
    ).parsed


async def asyncio_detailed(
    id: UUID,
    msg_id: str,
    *,
    client: AuthenticatedClient,
) -> Response[AccountRc | DeliveryRefusal]:
    """Resend

     Sends a webhook event again.

    Needs the `delivery.manage` scope. Give it to a key in the console as Manage
    database delivery, which asks for the same permission of you.

    Args:
        id (UUID):
        msg_id (str):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AccountRc | DeliveryRefusal]
    """

    kwargs = _get_kwargs(
        id=id,
        msg_id=msg_id,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    id: UUID,
    msg_id: str,
    *,
    client: AuthenticatedClient,
) -> AccountRc | DeliveryRefusal | None:
    """Resend

     Sends a webhook event again.

    Needs the `delivery.manage` scope. Give it to a key in the console as Manage
    database delivery, which asks for the same permission of you.

    Args:
        id (UUID):
        msg_id (str):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AccountRc | DeliveryRefusal
    """

    return (
        await asyncio_detailed(
            id=id,
            msg_id=msg_id,
            client=client,
        )
    ).parsed
