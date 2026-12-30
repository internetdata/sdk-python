import datetime
from http import HTTPStatus
from typing import Any

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.account_rc import AccountRc
from ...models.usage_ranking import UsageRanking
from ...models.usage_refusal import UsageRefusal
from ...models.usage_top_by import UsageTopBy
from ...types import UNSET, Response, Unset


def _get_kwargs(
    *,
    since: datetime.datetime | Unset = UNSET,
    until: datetime.datetime | Unset = UNSET,
    by: UsageTopBy,
) -> dict[str, Any]:

    params: dict[str, Any] = {}

    json_since: str | Unset = UNSET
    if not isinstance(since, Unset):
        json_since = since.isoformat()
    params["since"] = json_since

    json_until: str | Unset = UNSET
    if not isinstance(until, Unset):
        json_until = until.isoformat()
    params["until"] = json_until

    json_by = by.value
    params["by"] = json_by

    params = {k: v for k, v in params.items() if v is not UNSET and v is not None}

    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/api/v1/iam/usage/top",
        "params": params,
    }

    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> AccountRc | UsageRanking | UsageRefusal | None:
    if response.status_code == 200:
        response_200 = UsageRanking.from_dict(response.json())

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

    if response.status_code == 429:
        response_429 = UsageRefusal.from_dict(response.json())

        return response_429

    if client.raise_on_unexpected_status:
        raise errors.UnexpectedStatus(response.status_code, response.content)
    else:
        return None


def _build_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> Response[AccountRc | UsageRanking | UsageRefusal]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: AuthenticatedClient,
    since: datetime.datetime | Unset = UNSET,
    until: datetime.datetime | Unset = UNSET,
    by: UsageTopBy,
) -> Response[AccountRc | UsageRanking | UsageRefusal]:
    """Top values

     Returns the most frequent values of one property of the organization's requests, or
    of the addresses it looked up.

    | `by` | Counts |
    |---|---|
    | `status`, `key` | Requests, by response status or by API key |
    | `client_ip`, `user_agent` | Requests, by source. The 50 most frequent values, with a null `total`
    |
    | `dataset` | Address lookups, by the dataset the address is in. One address can count in several |
    | `country`, `asn`, `company_type` | Address lookups, by a property of the address |
    | `kind` | All lookups, by type: address, AS number or domain |

    Lookups are classified once a day, for the previous UTC day. `through` is the last
    day included.

    Requires the `usage.read` scope. The console grants it to an API key as See usage.

    Args:
        since (datetime.datetime | Unset):
        until (datetime.datetime | Unset):
        by (UsageTopBy):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AccountRc | UsageRanking | UsageRefusal]
    """

    kwargs = _get_kwargs(
        since=since,
        until=until,
        by=by,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    *,
    client: AuthenticatedClient,
    since: datetime.datetime | Unset = UNSET,
    until: datetime.datetime | Unset = UNSET,
    by: UsageTopBy,
) -> AccountRc | UsageRanking | UsageRefusal | None:
    """Top values

     Returns the most frequent values of one property of the organization's requests, or
    of the addresses it looked up.

    | `by` | Counts |
    |---|---|
    | `status`, `key` | Requests, by response status or by API key |
    | `client_ip`, `user_agent` | Requests, by source. The 50 most frequent values, with a null `total`
    |
    | `dataset` | Address lookups, by the dataset the address is in. One address can count in several |
    | `country`, `asn`, `company_type` | Address lookups, by a property of the address |
    | `kind` | All lookups, by type: address, AS number or domain |

    Lookups are classified once a day, for the previous UTC day. `through` is the last
    day included.

    Requires the `usage.read` scope. The console grants it to an API key as See usage.

    Args:
        since (datetime.datetime | Unset):
        until (datetime.datetime | Unset):
        by (UsageTopBy):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AccountRc | UsageRanking | UsageRefusal
    """

    return sync_detailed(
        client=client,
        since=since,
        until=until,
        by=by,
    ).parsed


async def asyncio_detailed(
    *,
    client: AuthenticatedClient,
    since: datetime.datetime | Unset = UNSET,
    until: datetime.datetime | Unset = UNSET,
    by: UsageTopBy,
) -> Response[AccountRc | UsageRanking | UsageRefusal]:
    """Top values

     Returns the most frequent values of one property of the organization's requests, or
    of the addresses it looked up.

    | `by` | Counts |
    |---|---|
    | `status`, `key` | Requests, by response status or by API key |
    | `client_ip`, `user_agent` | Requests, by source. The 50 most frequent values, with a null `total`
    |
    | `dataset` | Address lookups, by the dataset the address is in. One address can count in several |
    | `country`, `asn`, `company_type` | Address lookups, by a property of the address |
    | `kind` | All lookups, by type: address, AS number or domain |

    Lookups are classified once a day, for the previous UTC day. `through` is the last
    day included.

    Requires the `usage.read` scope. The console grants it to an API key as See usage.

    Args:
        since (datetime.datetime | Unset):
        until (datetime.datetime | Unset):
        by (UsageTopBy):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AccountRc | UsageRanking | UsageRefusal]
    """

    kwargs = _get_kwargs(
        since=since,
        until=until,
        by=by,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: AuthenticatedClient,
    since: datetime.datetime | Unset = UNSET,
    until: datetime.datetime | Unset = UNSET,
    by: UsageTopBy,
) -> AccountRc | UsageRanking | UsageRefusal | None:
    """Top values

     Returns the most frequent values of one property of the organization's requests, or
    of the addresses it looked up.

    | `by` | Counts |
    |---|---|
    | `status`, `key` | Requests, by response status or by API key |
    | `client_ip`, `user_agent` | Requests, by source. The 50 most frequent values, with a null `total`
    |
    | `dataset` | Address lookups, by the dataset the address is in. One address can count in several |
    | `country`, `asn`, `company_type` | Address lookups, by a property of the address |
    | `kind` | All lookups, by type: address, AS number or domain |

    Lookups are classified once a day, for the previous UTC day. `through` is the last
    day included.

    Requires the `usage.read` scope. The console grants it to an API key as See usage.

    Args:
        since (datetime.datetime | Unset):
        until (datetime.datetime | Unset):
        by (UsageTopBy):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AccountRc | UsageRanking | UsageRefusal
    """

    return (
        await asyncio_detailed(
            client=client,
            since=since,
            until=until,
            by=by,
        )
    ).parsed
