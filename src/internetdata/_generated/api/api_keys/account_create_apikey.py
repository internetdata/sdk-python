from http import HTTPStatus
from typing import Any

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.account_create_apikey_request import AccountCreateApikeyRequest
from ...models.account_created_apikey import AccountCreatedApikey
from ...models.account_rc import AccountRc
from ...models.account_refusal import AccountRefusal
from ...types import Response


def _get_kwargs(
    *,
    body: AccountCreateApikeyRequest,
) -> dict[str, Any]:
    headers: dict[str, Any] = {}

    _kwargs: dict[str, Any] = {
        "method": "post",
        "url": "/api/v1/iam/apikeys",
    }

    _kwargs["json"] = body.to_dict()

    headers["Content-Type"] = "application/json"

    _kwargs["headers"] = headers
    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> AccountCreatedApikey | AccountRc | AccountRefusal | None:
    if response.status_code == 200:
        response_200 = AccountCreatedApikey.from_dict(response.json())

        return response_200

    if response.status_code == 400:
        response_400 = AccountRefusal.from_dict(response.json())

        return response_400

    if response.status_code == 401:
        response_401 = AccountRc.from_dict(response.json())

        return response_401

    if response.status_code == 403:
        response_403 = AccountRefusal.from_dict(response.json())

        return response_403

    if response.status_code == 409:
        response_409 = AccountRefusal.from_dict(response.json())

        return response_409

    if response.status_code == 429:
        response_429 = AccountRefusal.from_dict(response.json())

        return response_429

    if client.raise_on_unexpected_status:
        raise errors.UnexpectedStatus(response.status_code, response.content)
    else:
        return None


def _build_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> Response[AccountCreatedApikey | AccountRc | AccountRefusal]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: AuthenticatedClient,
    body: AccountCreateApikeyRequest,
) -> Response[AccountCreatedApikey | AccountRc | AccountRefusal]:
    """Create

     Creates an API key and returns its secret, which no list ever shows:
    keep it, or reveal it again later.

    Needs the `apikeys.manage` scope, or an API key with the
    `apikeys.create` scope, which the console grants as Make narrower
    keys. A key created by another key is limited to it:

    - Its scopes are scopes of the calling key. `apikeys.create`,
      `usage.read`, `alerts.manage` and `delivery.manage` cannot be passed
      on.
    - Its allowed addresses are within those of the calling key.
    - It expires no later than the calling key.

    Members who manage API keys receive an email for each key created this
    way. Revoking the calling key does not revoke the keys it created.

    A new key is accepted within about 30 seconds. Until then it is
    answered with `401`.

    Args:
        body (AccountCreateApikeyRequest):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AccountCreatedApikey | AccountRc | AccountRefusal]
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
    body: AccountCreateApikeyRequest,
) -> AccountCreatedApikey | AccountRc | AccountRefusal | None:
    """Create

     Creates an API key and returns its secret, which no list ever shows:
    keep it, or reveal it again later.

    Needs the `apikeys.manage` scope, or an API key with the
    `apikeys.create` scope, which the console grants as Make narrower
    keys. A key created by another key is limited to it:

    - Its scopes are scopes of the calling key. `apikeys.create`,
      `usage.read`, `alerts.manage` and `delivery.manage` cannot be passed
      on.
    - Its allowed addresses are within those of the calling key.
    - It expires no later than the calling key.

    Members who manage API keys receive an email for each key created this
    way. Revoking the calling key does not revoke the keys it created.

    A new key is accepted within about 30 seconds. Until then it is
    answered with `401`.

    Args:
        body (AccountCreateApikeyRequest):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AccountCreatedApikey | AccountRc | AccountRefusal
    """

    return sync_detailed(
        client=client,
        body=body,
    ).parsed


async def asyncio_detailed(
    *,
    client: AuthenticatedClient,
    body: AccountCreateApikeyRequest,
) -> Response[AccountCreatedApikey | AccountRc | AccountRefusal]:
    """Create

     Creates an API key and returns its secret, which no list ever shows:
    keep it, or reveal it again later.

    Needs the `apikeys.manage` scope, or an API key with the
    `apikeys.create` scope, which the console grants as Make narrower
    keys. A key created by another key is limited to it:

    - Its scopes are scopes of the calling key. `apikeys.create`,
      `usage.read`, `alerts.manage` and `delivery.manage` cannot be passed
      on.
    - Its allowed addresses are within those of the calling key.
    - It expires no later than the calling key.

    Members who manage API keys receive an email for each key created this
    way. Revoking the calling key does not revoke the keys it created.

    A new key is accepted within about 30 seconds. Until then it is
    answered with `401`.

    Args:
        body (AccountCreateApikeyRequest):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AccountCreatedApikey | AccountRc | AccountRefusal]
    """

    kwargs = _get_kwargs(
        body=body,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: AuthenticatedClient,
    body: AccountCreateApikeyRequest,
) -> AccountCreatedApikey | AccountRc | AccountRefusal | None:
    """Create

     Creates an API key and returns its secret, which no list ever shows:
    keep it, or reveal it again later.

    Needs the `apikeys.manage` scope, or an API key with the
    `apikeys.create` scope, which the console grants as Make narrower
    keys. A key created by another key is limited to it:

    - Its scopes are scopes of the calling key. `apikeys.create`,
      `usage.read`, `alerts.manage` and `delivery.manage` cannot be passed
      on.
    - Its allowed addresses are within those of the calling key.
    - It expires no later than the calling key.

    Members who manage API keys receive an email for each key created this
    way. Revoking the calling key does not revoke the keys it created.

    A new key is accepted within about 30 seconds. Until then it is
    answered with `401`.

    Args:
        body (AccountCreateApikeyRequest):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AccountCreatedApikey | AccountRc | AccountRefusal
    """

    return (
        await asyncio_detailed(
            client=client,
            body=body,
        )
    ).parsed
