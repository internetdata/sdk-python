from http import HTTPStatus
from typing import Any

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.account_org_members import AccountOrgMembers
from ...models.account_rc import AccountRc
from ...types import Response


def _get_kwargs() -> dict[str, Any]:

    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/api/v1/iam/org/members",
    }

    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> AccountOrgMembers | AccountRc | None:
    if response.status_code == 200:
        response_200 = AccountOrgMembers.from_dict(response.json())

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
) -> Response[AccountOrgMembers | AccountRc]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: AuthenticatedClient,
) -> Response[AccountOrgMembers | AccountRc]:
    """Members

     Lists the members of your organization. Adding or removing one is an
    emailed invitation in the console, not an API call.

    Modeling it as one here would promise something this API does not do.

    Needs the `org.read` scope.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AccountOrgMembers | AccountRc]
    """

    kwargs = _get_kwargs()

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    *,
    client: AuthenticatedClient,
) -> AccountOrgMembers | AccountRc | None:
    """Members

     Lists the members of your organization. Adding or removing one is an
    emailed invitation in the console, not an API call.

    Modeling it as one here would promise something this API does not do.

    Needs the `org.read` scope.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AccountOrgMembers | AccountRc
    """

    return sync_detailed(
        client=client,
    ).parsed


async def asyncio_detailed(
    *,
    client: AuthenticatedClient,
) -> Response[AccountOrgMembers | AccountRc]:
    """Members

     Lists the members of your organization. Adding or removing one is an
    emailed invitation in the console, not an API call.

    Modeling it as one here would promise something this API does not do.

    Needs the `org.read` scope.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AccountOrgMembers | AccountRc]
    """

    kwargs = _get_kwargs()

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: AuthenticatedClient,
) -> AccountOrgMembers | AccountRc | None:
    """Members

     Lists the members of your organization. Adding or removing one is an
    emailed invitation in the console, not an API call.

    Modeling it as one here would promise something this API does not do.

    Needs the `org.read` scope.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AccountOrgMembers | AccountRc
    """

    return (
        await asyncio_detailed(
            client=client,
        )
    ).parsed
