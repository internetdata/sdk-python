# [<img src="https://s3.internetdata.io/internetdata-public/brand/mark.svg" alt="InternetData" height="28"/>](https://internetdata.io/?utm_source=readme&utm_medium=referral&utm_campaign=sdk-python) InternetData Python Client Library

[![PyPI](https://img.shields.io/pypi/v/internetdata.svg)](https://pypi.org/project/internetdata/)
[![license](https://img.shields.io/pypi/l/internetdata.svg)](LICENSE)

The official Python client library for the [InternetData](https://internetdata.io/?utm_source=readme&utm_medium=referral&utm_campaign=sdk-python) API.

It tells you what every InternetData database says about an IP address, an AS or a domain: where it is, who runs it, whether it is a VPN, proxy, Tor node or hosting server, and what it serves. It also downloads the databases your organization is licensed for.

## Getting Started

```bash
pip install internetdata
```

Requires Python 3.11 or newer. Type hints are included, and the package ships `py.typed`.

## Usage

**Start with a free API key**, no card needed: create one in the [console](https://app.internetdata.io/?utm_source=readme&utm_medium=referral&utm_campaign=sdk-python) and pass it in. A free key answers the basics on its organization's quota: the Tor, relay and anycast flags, the hostname, `location` to the country and `asn` without its `type`, an AS's registry row, and a domain's registration and record-type flags. Past the quota, each lookup raises `quota_exceeded` until the quota resets. A paid plan answers more, the company and its abuse contact, the VPN and proxy flags, the city, WHOIS, the services and a domain's records among them, at the volume you need ([pricing](https://internetdata.io/pricing?utm_source=readme&utm_medium=referral&utm_campaign=sdk-python)).

```python
import os

from internetdata import InternetData

client = InternetData(os.environ["INTERNETDATA_API_KEY"])

result = client.lookup("146.70.116.130")
print(result.location.country)    # 'AT'
print(result.asn.name)            # 'M247 Europe SRL'
print(result.is_tor)              # False
```

The client holds an HTTP connection pool, so use it as a context manager, or call `client.close()` when you are done with it:

```python
with InternetData(os.environ["INTERNETDATA_API_KEY"]) as client:
    print(client.lookup("146.70.116.130").asn.name)
```

### On a paid plan

A paid plan answers more: the VPN, proxy, hosting and CDN flags, the detail behind each flag, the city, the company and its abuse contact, the WHOIS records and more, each on a plan that includes it, at the volume you need ([pricing](https://internetdata.io/pricing?utm_source=readme&utm_medium=referral&utm_campaign=sdk-python)). The same call and the same key, with more in the answer:

```python
result = client.lookup("146.70.116.130")
print(result.is_vpn)              # True
print(result.vpn.provider)        # 'mullvad'
print(result.location.city)       # 'Vienna'
print(result.company.name)        # who uses the address
print(result.bot.agents)          # ('Googlebot',) for a crawler's address
```

A member your plan does not include reads `None`, the company and the bot detail among them, so check before reading into one.

`is_ispproxy` and `ispproxy` are on a paid plan that includes them too: an ISP proxy, a proxy server in a datacenter on address space an internet service provider registers or announces, so you can treat it apart from a datacenter proxy (`is_dcproxy`). `ispproxy` names the proxy network where one is known and how sure we are (`confidence`: `high`, `medium` or `low`), and is empty when `is_ispproxy` is false.

`is_place` is on a paid plan: whether the address's range serves a place, such as an airport, a hotel or a campus. `place` is on a paid plan that includes it, and names the place (`category`, `name`, `brand`, `city`, `region`, `country`, `iata` for an airport, and `confidence`: `high` or `medium`); it is empty when `is_place` is false. A plan that includes the place's point adds `latitude` and `longitude`, each a float, or `None` for a place that moves, never `0`, and `coord_precision`, which says what they point at: `place`, `address`, `postal_code` or `city`.

```python
if result.is_place:
    print(result.place.category)  # 'airport'
    print(result.place.iata)      # 'LHR'
```

### Async

Everything above works the same way under asyncio, with `AsyncInternetData`:

```python
import asyncio
import os

from internetdata import AsyncInternetData

async def main():
    async with AsyncInternetData(os.environ["INTERNETDATA_API_KEY"]) as client:
        result = await client.lookup("146.70.116.130")
        print(result.asn.name)   # 'M247 Europe SRL'

asyncio.run(main())
```

### Your own address

```python
result = client.my_ip()
print(result.ip)   # the address we saw this call come from
```

Same answer `lookup` would give for that address, and it counts against your organization's quota the same way. It is deliberately not cached: which address you are is the whole question, and a machine that moves between networks would otherwise be told where it used to be.

### Your plan and usage

```python
acct = client.my_entitlement()
print(acct.plan.key)          # the plan's key, never renamed
print(acct.plan.name)         # the name to show
print(acct.usage.requests)    # 580
print(acct.usage.window_end)  # when the quota resets
```

Usage counts against your organization's quota, from `window_start` to `window_end`: the same number a lookup is gated on. `hard_limit` is where answers stop (on the free plan, the quota); `None` means never, the normal state of a paid plan with no overage cap, which is not the same as zero.

Both are on the async client too: `await client.my_ip()` and `await client.my_entitlement()`.

### Batch lookup

Look up as many addresses as you like at once. Bogons and cached answers are handled locally, and everything else goes to the batch endpoint in chunks of up to 1000 addresses, in parallel. The batch endpoint needs a paid plan:

```python
results = client.lookup_batch(["146.70.116.130", "8.8.8.8", "1.1.1.1"])

for ip, result in results.items():
    if isinstance(result, Exception):
        print(f"{ip}: {result}")
        continue
    print(f"{ip}: {result.is_vpn}")
```

Results are keyed by address, in the order you first listed each one, so duplicates in your list collapse into a single entry and one address failing never loses the rest: it carries its error as its value, with the status the API would have given that address on its own. A chunk the API refuses with a spent quota (a `429` without `Retry-After`) is not retried: each address in it carries `quota_exceeded`. An entry whose `cap_reached` is true (none is today) is that entry's [`CappedAnswerError`](#a-capped-answer), and its `result` holds the answer.

How many chunks are in flight at once, how many times a failed chunk is retried and how long each request may take are configurable per call:

```python
results = client.lookup_batch(many_ips, concurrency=4, retries=4, timeout=30)
```

### Is that crawler who it says it is?

Pass the `User-Agent` the visitor sent, and on a paid plan that includes it the answer's `user_agent` says which client it names and whether this address is it: `verified` when its operator vouches for the address, `spoofed` when it does not, `unverifiable` for a bot nothing published can confirm, and `not_bot` for a browser, an app or a script. A batch takes a map from address to agent, and an address with none sends none. A free key's answer never carries `user_agent`.

```python
result = client.lookup("66.249.66.1", user_agent=request_user_agent)
if result.user_agent is not None and result.user_agent.verdict == "verified":
    print(f"a real {result.user_agent.agent}")

results = client.lookup_batch(
    ["66.249.66.1", "146.70.116.130"],
    user_agents={"66.249.66.1": "Googlebot/2.1 (+http://www.google.com/bot.html)"},
)
```

An answer for an address and an agent is cached apart from the address's plain answer and from another agent's. An empty agent sends none, and a bogon carries none.

### Caching

Answers are cached by default, so repeat lookups of the same address are free:

```python
client = InternetData(os.environ["INTERNETDATA_API_KEY"])

result = client.lookup("146.70.116.130")
print(result.asn.name)    # API request

result2 = client.lookup("146.70.116.130")
print(result2.asn.name)   # no API request, result was cached
```

You can change the default cache variables (max size, TTL in seconds, etc) on initialization, or even disable it:

```python
client = InternetData(cache_max_size=50_000, cache_ttl=6 * 60 * 60)
client_no_cache = InternetData(cache=False)
```

A capped answer (none is served today) is cached for a minute at most. Each lookup it answers raises again, from the cache, and sends no request.

### Private and reserved addresses

Private, loopback, link-local, documentation and multicast addresses (and their IPv6 equivalents, including the 6to4 and Teredo ranges) are in no database. The library answers them locally, so they cost no request and no quota:

```python
result = client.lookup("192.168.1.1")
result.is_bogon   # True
result.is_vpn     # False
```

The answer has the widest shape the API gives, whatever your plan, so don't read your plan off it. The check is available on the client, which is handy when your inputs are addresses anyway:

```python
client.is_bogon("10.0.0.1")   # True
client.is_bogon("8.8.8.8")    # False
```

It is also importable on its own, if you want it without a client:

```python
from internetdata import is_bogon

is_bogon("10.0.0.1")   # True
```

### AS and domain lookups

```python
asn = client.lookup_asn(9009)
print(asn.name, asn.registry)    # M247 Europe SRL ripe

domain = client.lookup_domain("example.com")
print(domain.is_registered, domain.has_mx)   # True True
```

On a paid plan an AS answer also carries more, each on a plan that includes it: its Whois record, its counts, every prefix it announces, its rank, Tier 1 flag, upstreams, peers and downstreams, and the domains it hosts. A domain answer carries its DNS records, the network announcing each of its addresses, the other domains on its first IPv4 address, its organization's IP ranges and the domains they are listed under, `is_disposable`, what its home page says and links to, and the domains whose home page redirects or links to it, each on a plan that includes it. Neither is cached, and neither goes through the batch. `lookup` takes addresses alone, and refuses an AS or a domain with a `bad_request` before sending anything.

### Errors

Failures raise an `InternetDataError` carrying a `kind` and a `retryable` flag:

```python
from internetdata import InternetDataError

try:
    client.lookup("1.1.1.1")
except InternetDataError as err:
    print(err.kind, err.retryable, err.message)
```

`kind` is one of `bad_request`, `unauthorized`, `forbidden`, `rate_limited`, `quota_exceeded`, `server_error` or `network`. `message` is the API's own: a lookup's error message, or a database call's result code, passed through as it was sent, so you can switch on `NOT_LICENSED` against `LICENSE_EXPIRED` without reading the status.

A request that runs past its `timeout` fails with `network`, and is retried like any other network failure. The default is 30 seconds per attempt, body included, so a retried call can take longer in total. A database transfer is exempt, so `download` and `download_bytes` are never cut off part way through a large file. Set it on the client, or on a single `lookup`, `lookup_asn`, `lookup_domain`, `my_ip`, `my_entitlement`, `lookup_batch`, `oauth` or `database` call (transfers aside), in seconds:

```python
client = InternetData(timeout=10)
result = client.lookup("146.70.116.130", timeout=2)
```

`None` means no bound on the client, and the client's own on a call. Anything else that is not a number greater than 0 raises `ValueError` where it is set, before any request is made.

**Changed in 2.1.0:** the default was 10 seconds, and it bounded each read of a response rather than the whole attempt, so a response trickling in slowly could run past it for as long as the server kept sending.

**Changed in 2.2.0:** a timeout of 0 or less, NaN or a string used to be accepted, and failed every call.

Note that `rate_limited` and `quota_exceeded` both arrive as HTTP 429 and are not the same thing. A rate limit carries `Retry-After`, and retrying after it works. One without it is `quota_exceeded`: your organization's quota is spent (or a paid key's overage cap is reached), or with no key your address has used its own quota, and that lasts until the quota resets. It can also be a refusal from something in between, such as a proxy. The library retries rate limits for you, but never `quota_exceeded`, and nothing else you sent either.

#### A capped answer

The API answers a spent quota with a `429`, raised as `quota_exceeded`. An answer whose `cap_reached` is true (none does today) raises `CappedAnswerError`, kind `quota_exceeded`, with the answer as its `result`, so an integration never runs on without the fields it was built on. It is an `InternetDataError` with `retryable` false and status 200:

```python
from internetdata import CappedAnswerError

try:
    result = client.lookup("146.70.116.130")
except CappedAnswerError as err:
    result = err.result   # the answer the API served
```

`lookup`, `my_ip`, `lookup_asn` and `lookup_domain` raise it, on both clients, whether the answer is fresh or comes from the cache, and no client option turns it off. In a batch it is that entry's value, and the batch still returns. A private address never raises it.

**Changed in 3.0.0:** a capped answer used to be returned with `cap_reached` true, rather than raised.

### Database downloads

Every database call needs an API key carrying the `db.download` scope. Create one in the console, then:

```python
import os
from internetdata import InternetData

client = InternetData(os.environ["INTERNETDATA_API_KEY"])

for family in client.database.list():
    print(family.base, family.standing, [v.id for v in family.versions])
```

#### The catalog

`list` answers database FAMILIES. A license is held against a family, while a download names a specific version, so the IDs the other calls take come from each family's `versions`:

```python
for family in client.database.list():
    if family.standing != "licensed":
        continue
    for version in family.versions:
        print(version.id, version.formats)   # 'bogon_ip_v1' ('csvgz', 'mmdb')
```

`standing` is `licensed`, `expired` or `unlicensed`, and `license_type` is what your license lets you do with the data (`evaluation`, `standard`, `redistribute`, or `None` when there is no license). A family you have never bought is still listed, as `unlicensed`, so you can see what else exists.

A rolling license also carries `renews_at`, when it next renews, and `notice_due_at`, the last day you can give notice of non-renewal for that term. Both are `None` when there is no license, when it has no defined term, or when `expires` sets a hard stop instead. `DATABASE_FORMATS`, `STANDINGS` and `LICENSE_TYPES` hold the published values at runtime, for checking one that came from a flag or a form before you make a call.

#### What is inside a build

`metadata` is cheap enough to poll. It answers when the build was generated, how many rows it has, its columns and a few real rows, and the size of each format in bytes, all without moving the file:

```python
meta = client.database.metadata("bogon_ip_v1")

print(meta.updated)                  # datetime.date(2026, 9, 4)
print(meta.entries)                  # 1234
print(meta.size["csvgz"])            # 760
print([c.name for c in meta.schema["csvgz"]])
```

Checking `size` before a download is worth the round trip: the catalog spans a few hundred bytes to several gigabytes.

#### Downloading

Three ways, depending on what you want to do with the bytes:

```python
url = client.database.download_url("bogon_ip_v1", "csvgz")
raw = client.database.download_bytes("bogon_ip_v1", "csvgz")
written = client.database.download("bogon_ip_v1", "mmdb", "./bogon_ip_v1.mmdb")
```

`download_url` hands back a time-limited link straight to object storage. It carries its own signature and none of your API key, so you can pass it to `curl`, a job runner or anything else that speaks HTTP. The link only has to be valid when a transfer starts, so one already running isn't cut off when it lapses.

`download` streams to a file, so nothing larger than a chunk is ever held in memory. The bytes land in a neighboring `.part` file that is moved into place only once the whole transfer has arrived, so a failed refresh leaves the copy you already had untouched. `download_bytes` holds the whole file in memory, so reach for it only at the small end of the catalog.

Either way a link that cannot be fetched, or a transfer cut short, fails with `network` rather than handing you a truncated file, and the key is never sent to object storage.

Each of the three downloads the build that is live unless you name one. A `database.updated` webhook names the build it announces and carries its `sha256`, so a receiver that downloads after the next publish asks for that build to get the file the hash is of:

```python
client.database.download("vpn_ip_v1", "mmdb", "./vpn_ip_v1.mmdb", build=event["data"]["build"])
```

A build is kept 7 days. Past that the call raises `bad_request` with the message `BUILD_GONE`, and downloading without `build` fetches the live one.

Verify what you fetched against the published digests:

```python
import hashlib

digests = client.database.checksums("bogon_ip_v1", "csvgz")
assert hashlib.sha256(raw).hexdigest() == digests["sha256"]
```

#### Download history

`downloads` answers your organization's recent attempts, newest first, refused ones included, so a download that stopped working shows why:

```python
for attempt in client.database.downloads(limit=20):
    print(attempt.created, attempt.dataset_id, attempt.outcome, attempt.http_status)
```

From 2.3.0, `list`, `metadata`, `checksums`, `downloads` and `download_url` each take a keyword-only `timeout` in seconds, bounding each attempt at that one call in place of the client's; `None` there means the client's own rather than no bound. `download` and `download_bytes` deliberately take none and raise `TypeError` if handed one, rather than accepting it and quietly doing nothing: a transfer runs to gigabytes and minutes, so any bound that suits a JSON call would abandon a healthy download. `download_url` does take one, because minting the link is an ordinary API request - it bounds that request, not whatever you do with the link afterwards:

```python
catalog = client.database.list(timeout=2)
```

InternetData's database API has no quota, so you won't see `quota_exceeded` from it.

### Sign in with OAuth (device flow)

A program running on someone's own machine can let them sign in with a browser and pick one of their API keys, instead of asking them to paste it:

```python
from internetdata import InternetData

with InternetData() as signin:
    device = signin.oauth.device_authorization(
        "your-client-id", scope="account.read apikeys.read apikeys.reveal"
    )
    print(f"Open {device.verification_uri} and enter {device.user_code}")
    tokens = signin.oauth.poll_device_token("your-client-id", device)

if tokens.apikey is None:
    raise SystemExit("No API key was picked")
client = InternetData(tokens.apikey)
```

A refusal raises `OauthAccessDeniedError` and a code that ran out raises `OauthExpiredTokenError`. `client.oauth.revoke("your-client-id", tokens.refresh_token)` signs the machine out. Only a client we registered, such as our CLI, can use the device flow: an app of your own signs people in with the authorization code flow below.

### Sign in with OAuth (authorization code)

An app that can take a browser redirect signs the person in there instead, with a PKCE pair made for that one sign-in:

```python
from internetdata import InternetData

signin = InternetData()
redirect_uri = "http://127.0.0.1:8765/callback"
pkce = signin.oauth.create_pkce()

url = signin.oauth.authorization_url(
    "your-client-id", redirect_uri, pkce.challenge, scope="apikeys.use", state="your-state"
)
# Open url in the browser. Its redirect to redirect_uri carries code and state.
tokens = signin.oauth.exchange_authorization_code("your-client-id", code, pkce.verifier, redirect_uri)
```

Check that `state` came back as you sent it before you exchange `code`, which works once. The client ID can also be the https URL of a client metadata document your app serves, and such an app is never handed a key, so `tokens.apikey` stays `None`.

### Register a client

An app with no client ID, and no client metadata document to use as one, registers itself, then signs in with the `client_id` it gets back as the client ID for `authorization_url` and `exchange_authorization_code`:

```python
client = InternetData()
registration = client.oauth.register(
    ["http://127.0.0.1:8765/callback"], client_name="Your App"
)
```

Each redirect URI must be https on a public host name, or http on a loopback address, which then matches any port. Nothing is kept until a person approves the client, so an app with no client ID saved can register again.

### Fields your plan does not include

A free key's answers, the basics, leave out the VPN, proxy, hosting, CDN, bot, carrier, satellite, SSH, SMTP, web, DNS resolver, BitTorrent and place flags, the detail behind every flag but Tor's and relay's (`bot`, whose bot uses the address, and `place`, the place the range serves, included), the city and region, the kind of network the AS runs (`asn.type`), the company and the abuse contact (`company`, `abuse`), the Whois records and the reverse IP domains (`reverse_ip`; `hosted_domains` is its deprecated twin, served beside it until a later major). Every one is `None` when the answer leaves it out, which means "not in your plan" rather than "checked, and no", inside `location` and `asn` too: never `False`, `""` or an empty object. `result.raw` is the answer as served, if you need to tell a member the API sent as `false` from one it left out. A key's answer carries `cap_reached`, false on every answer today: a key past its organization's quota, or a paid key's overage cap, is refused with a `429` rather than answered, and [a capped answer](#a-capped-answer) raises.

```python
result.flagged("is_hosting")   # False rather than None on a plan without it
result.is_hosting is None      # True in the basics: not in your plan
result.is_bot is None          # True in the basics, which leave it out
result.is_ispproxy is None     # True in the basics, which leave it out
result.is_place is None        # True in the basics, which leave it out
result.asn.type is None        # True in the basics, which leave it out
result.company is None         # True in the basics, which leave `company` out
result.abuse is None           # True in the basics, which leave `abuse` out
result.location.city is None   # True in the basics
"is_bot" in result.raw         # False in the basics: it was not in the answer
```

### A value the API adds

From 2.16.0, a plan's `tier`, a database's `standing` and `license_type`, a version's `formats` and a download's `outcome` and `format` read a value the API adds later as the string served, rather than failing the call. Compare against the values you know and keep a fallback:

```python
if family.standing == "licensed":
    ...  # download it
elif family.standing not in STANDINGS:
    ...  # a standing this release does not know yet
```

A request still names only the formats in `DATABASE_FORMATS`, and any other is refused before anything is sent.

## Other Libraries

There are official InternetData client libraries available for many languages including PHP, Python, Go, Java, and Ruby. See our GitHub at https://github.com/internetdata for more.

## About InternetData

Geolocation, anonymity, ownership, network, service and domain data for any IP address, AS or domain, by API or as databases you download.

[<picture><source media="(prefers-color-scheme: dark)" srcset="https://s3.internetdata.io/internetdata-public/brand/logo-dark.svg"><img src="https://s3.internetdata.io/internetdata-public/brand/logo.svg" alt="InternetData" height="40"/></picture>](https://internetdata.io/?utm_source=readme&utm_medium=referral&utm_campaign=sdk-python)

## License

This project is licensed under the [MIT License](LICENSE).
