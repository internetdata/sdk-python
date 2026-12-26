"""Text that is no IP address is refused before anything is sent, and the refusal never repeats
the text, which a visitor may have written into a forwarded header.
"""

from __future__ import annotations

from typing import Any

import httpx
import pytest
from helpers import TESTDATA, ClientFactory

from internetdata import InternetDataError

NOT_ADDRESSES: dict[str, Any] = TESTDATA["notAddresses"]

MESSAGE = "not an IP address: look up an AS with lookup_asn, and a domain with lookup_domain"


@pytest.mark.parametrize("text", NOT_ADDRESSES["texts"], ids=repr)
def test_corpus_text_that_is_no_address_is_refused_with_nothing_sent(
    make_client: ClientFactory, text: str
) -> None:
    sent: list[str] = []

    def serve(request: httpx.Request) -> httpx.Response:
        sent.append(request.url.path)
        return httpx.Response(200, json={})

    client = make_client(transport=httpx.MockTransport(serve))
    expect = NOT_ADDRESSES["expect"]

    with pytest.raises(InternetDataError) as refused:
        client.lookup(text)

    err = refused.value
    assert (err.kind, err.retryable, err.status) == (expect["kind"], expect["retryable"], None)
    assert str(err).startswith(expect["messageStarts"])
    # The whole message, so it can hold none of the text.
    assert str(err) == MESSAGE
    assert err.__cause__ is None
    assert len(sent) == expect["requests"]


def test_a_value_that_is_no_address_object_is_not_repeated_either(
    make_client: ClientFactory,
) -> None:
    client = make_client(transport=httpx.MockTransport(lambda _: httpx.Response(200, json={})))

    with pytest.raises(InternetDataError) as refused:
        client.lookup(b"visitor-text")  # type: ignore[arg-type]

    assert str(refused.value) == MESSAGE
