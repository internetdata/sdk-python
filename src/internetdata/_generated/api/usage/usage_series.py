import datetime
from http import HTTPStatus
from typing import Any

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.account_rc import AccountRc
from ...models.usage import Usage
from ...models.usage_refusal import UsageRefusal
from ...models.usage_series_by import UsageSeriesBy
from ...types import UNSET, Response, Unset


def _get_kwargs(
    *,
    since: datetime.datetime | Unset = UNSET,
    until: datetime.datetime | Unset = UNSET,
    by: UsageSeriesBy | Unset = UNSET,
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

    json_by: str | Unset = UNSET
    if not isinstance(by, Unset):
        json_by = by.value

    params["by"] = json_by

    params = {k: v for k, v in params.items() if v is not UNSET and v is not None}

    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/api/v1/iam/usage",
        "params": params,
    }

    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> AccountRc | Usage | UsageRefusal | None:
    if response.status_code == 200:
        response_200 = Usage.from_dict(response.json())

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
) -> Response[AccountRc | Usage | UsageRefusal]:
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
    by: UsageSeriesBy | Unset = UNSET,
) -> Response[AccountRc | Usage | UsageRefusal]:
    """Series

     Returns the number of requests the organization made in each interval of a period.
    Intervals are hours for a period of up to 14 days, and days for a longer one. The
    default period is the last 30 days.

    Without `by`, the counts are the ones the quota and invoices use, and `exact` is
    `true` for a period that starts within the last 90 days. With `by`, the counts come
    from the request log, which includes refused requests.

    Requires the `usage.read` scope. The console grants it to an API key as See usage.

    Args:
        since (datetime.datetime | Unset):
        until (datetime.datetime | Unset):
        by (UsageSeriesBy | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AccountRc | Usage | UsageRefusal]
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
    by: UsageSeriesBy | Unset = UNSET,
) -> AccountRc | Usage | UsageRefusal | None:
    """Series

     Returns the number of requests the organization made in each interval of a period.
    Intervals are hours for a period of up to 14 days, and days for a longer one. The
    default period is the last 30 days.

    Without `by`, the counts are the ones the quota and invoices use, and `exact` is
    `true` for a period that starts within the last 90 days. With `by`, the counts come
    from the request log, which includes refused requests.

    Requires the `usage.read` scope. The console grants it to an API key as See usage.

    Args:
        since (datetime.datetime | Unset):
        until (datetime.datetime | Unset):
        by (UsageSeriesBy | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AccountRc | Usage | UsageRefusal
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
    by: UsageSeriesBy | Unset = UNSET,
) -> Response[AccountRc | Usage | UsageRefusal]:
    """Series

     Returns the number of requests the organization made in each interval of a period.
    Intervals are hours for a period of up to 14 days, and days for a longer one. The
    default period is the last 30 days.

    Without `by`, the counts are the ones the quota and invoices use, and `exact` is
    `true` for a period that starts within the last 90 days. With `by`, the counts come
    from the request log, which includes refused requests.

    Requires the `usage.read` scope. The console grants it to an API key as See usage.

    Args:
        since (datetime.datetime | Unset):
        until (datetime.datetime | Unset):
        by (UsageSeriesBy | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AccountRc | Usage | UsageRefusal]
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
    by: UsageSeriesBy | Unset = UNSET,
) -> AccountRc | Usage | UsageRefusal | None:
    """Series

     Returns the number of requests the organization made in each interval of a period.
    Intervals are hours for a period of up to 14 days, and days for a longer one. The
    default period is the last 30 days.

    Without `by`, the counts are the ones the quota and invoices use, and `exact` is
    `true` for a period that starts within the last 90 days. With `by`, the counts come
    from the request log, which includes refused requests.

    Requires the `usage.read` scope. The console grants it to an API key as See usage.

    Args:
        since (datetime.datetime | Unset):
        until (datetime.datetime | Unset):
        by (UsageSeriesBy | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AccountRc | Usage | UsageRefusal
    """

    return (
        await asyncio_detailed(
            client=client,
            since=since,
            until=until,
            by=by,
        )
    ).parsed
