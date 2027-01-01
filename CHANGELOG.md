# Changelog

What each release changed for you, newest first. Each line is a commit's summary, linked to its full description and diff. Releases before 2.4.1 are described by their release commits.

## 3.8.3 - 2027-01-01

### Fixes

- Reject backslashes and control characters before a base URL's path ([`75bee88`](https://github.com/internetdata/sdk-python/commit/75bee88f2029fa1e3c8a78106bf956c32b91f208))
- Recognize more crawlers when allow_bots is enabled ([`172425d`](https://github.com/internetdata/sdk-python/commit/172425d0cac32b6eafaf41a30c2caf267950f715))

## 3.8.2 - 2026-12-30

### Fixes

- Type hints: ip_selector may answer an address object, and on_warn may be async ([`58bd23d`](https://github.com/internetdata/sdk-python/commit/58bd23dbe94cf3d33689ad72925895c7595fe94b))
- Send U+FFFD in place of a lone surrogate in a user agent ([`f2a9294`](https://github.com/internetdata/sdk-python/commit/f2a929470598350cdf2d101b9d603af7d81432e5))
- Middleware: an async on_warn holds a request for its own lines alone ([`dc07d12`](https://github.com/internetdata/sdk-python/commit/dc07d124d4715e0adf88f00e7bd7aaad7bff0937))
- The wait between retries stops growing at a minute ([`1764ca3`](https://github.com/internetdata/sdk-python/commit/1764ca30a6b0951c66197cf0474a79ae6a692612))
- Give each call its own result.raw, so editing one answer changes no later one ([`db68093`](https://github.com/internetdata/sdk-python/commit/db6809370753fc88099b562bfb9640dd52227ea4))
- Middleware: a depth or a term it cannot use is refused where it is set ([`1f93148`](https://github.com/internetdata/sdk-python/commit/1f93148e9eea450b6d66ce4a3d1b77ffe69e51a3))
- Middleware: log a lookup that raises anything but the library's error ([`dad3946`](https://github.com/internetdata/sdk-python/commit/dad3946140aa5d9e37d517e2ccbab1a5d40f1e48))
- Middleware: printing its options no longer shows the API key or a base_url password ([`bf5575a`](https://github.com/internetdata/sdk-python/commit/bf5575aea1a878172f3a6f3ea78e8f10802c9fcf))
- Middleware: recognize more crawlers ([`f45f3b6`](https://github.com/internetdata/sdk-python/commit/f45f3b6b1077d84f8954cf3ee966b3f282829abf))
- Refuse every @ past the host in base_url: write a literal one as %40 ([`54a537c`](https://github.com/internetdata/sdk-python/commit/54a537c9bfc026e813c023f7df70ce1d3fa0eab7))
- Take the published spec of 2026-12-29: new words for a low ISP proxy confidence ([`4418cda`](https://github.com/internetdata/sdk-python/commit/4418cdad0d97db584b5d7a6386c600e7047b62e0))

## 3.8.1 - 2026-12-29

### Fixes

- Middleware: an async on_warn holds a request no longer than its timeout ([`46f8846`](https://github.com/internetdata/sdk-python/commit/46f8846ddca799a2ef967db0870ef96ebf8c10ce))
- An answer past what Python can read is a server_error, not a raw error ([`462afe5`](https://github.com/internetdata/sdk-python/commit/462afe5f64fe65fb44eb7e85c5ffc275c3b5eb4a))
- A batch that waited on a canceled one asks again as one batch ([`5858550`](https://github.com/internetdata/sdk-python/commit/5858550ba1b4cce079b7afb7535bf88c3df0fa0a))
- Refuse a base_url whose password ends the host early ([`09ea10a`](https://github.com/internetdata/sdk-python/commit/09ea10a3534e4b3f96c360518219ba01f5d8e1b5))
- Middleware: an async on_warn no longer loses its warnings ([`0e3d5c2`](https://github.com/internetdata/sdk-python/commit/0e3d5c27d899784ebc8055b8fa52c983c4ab6913))
- Middleware: look up an address written with its port or as an ipaddress object ([`3364df8`](https://github.com/internetdata/sdk-python/commit/3364df86e51ba89b959608efbfcd49872e7ff22f))
- Middleware: recognize three more crawlers ([`69f71e8`](https://github.com/internetdata/sdk-python/commit/69f71e8d39cc4db163e3980f7a3c2d1221e0cc48))

## 3.8.0 - 2026-12-28

### Features

- Take API spec 2026.12.27.2: a proxy detail says how the address matched ([`be1e918`](https://github.com/internetdata/sdk-python/commit/be1e9185fac398ef1f59613c9e9c1a40f30332c3))

### Fixes

- Middleware: an async skip or ip_selector is refused where it is set ([`7b22a3b`](https://github.com/internetdata/sdk-python/commit/7b22a3be58fbd45f53897a0b0e99610f1db5cac1))
- Middleware: a skip that answers a coroutine skips nobody ([`6505095`](https://github.com/internetdata/sdk-python/commit/650509520214802fddaa4089f6c7d0033ed645d1))
- Middleware: recognize five more crawlers ([`b9508ff`](https://github.com/internetdata/sdk-python/commit/b9508ffc7063a2bea30c4e1793fd7c3005330ad1))
- Text no request can hold fails as the library's own error ([`7022202`](https://github.com/internetdata/sdk-python/commit/7022202ab05566507b241cf32558c9c27b64d915))
- Keep over-long batch lines from failing the addresses sent with them ([`a0a70d5`](https://github.com/internetdata/sdk-python/commit/a0a70d500138fedec9a1bf007d1058ad0655b318))
- With an API key, a login in base_url no longer takes its place ([`b2c5692`](https://github.com/internetdata/sdk-python/commit/b2c5692febfe2e3a75be56eec376f03934d8dd74))
- Sign in at the apex when base_url holds a login, and keep the login off it ([`9fc9a3d`](https://github.com/internetdata/sdk-python/commit/9fc9a3d2f1ed600f0feb68214fc5f312333a9f61))
- download_url hands back only a whole http or https link ([`0f2a199`](https://github.com/internetdata/sdk-python/commit/0f2a199221b4381dd4c67e97a48ac2504c12941c))

## 3.7.1 - 2026-12-27

### Fixes

- print(vars(client)) no longer shows the API key ([`1d0a676`](https://github.com/internetdata/sdk-python/commit/1d0a67655f956a341ddc2c2fa04bb7fed48f7e15))
- A base_url no request can be sent to is refused where the client is built ([`9fe89e0`](https://github.com/internetdata/sdk-python/commit/9fe89e0ae9d95b53d4fbeacc7b4adbc9451f6694))
- A base_url without http:// or https://, or with no host, is refused too ([`1f816a1`](https://github.com/internetdata/sdk-python/commit/1f816a100ed9f33d4615560147be7fb4acec44ad))
- Middleware: a 404 for a zoned address is not logged ([`4299ca9`](https://github.com/internetdata/sdk-python/commit/4299ca99e658e910428e94a213408b39133d4216))
- Middleware: read four more crawlers' names ([`4212818`](https://github.com/internetdata/sdk-python/commit/42128182d058844fd3deb8e3009fd2e3c2a65909))

## 3.7.0 - 2026-12-26

### Features

- Take API spec 2026.12.25: a place carries its region and how exact its point is ([`4d0d12b`](https://github.com/internetdata/sdk-python/commit/4d0d12b00cc5472b968c0e89e33509656eb5337f))

### Fixes

- Middleware: recognize seven more crawlers ([`446b1c0`](https://github.com/internetdata/sdk-python/commit/446b1c05dbaafbb545956410dc88faa7da008f30))
- Middleware: recognize FeedBlitz, Inoreader, FastCron, Feedbin, Hydrozen and OpenRSS ([`de0f3ab`](https://github.com/internetdata/sdk-python/commit/de0f3abd8b9e913dc0277f364eb0e813e674d1ba))
- lookup's refusal of text that is no IP address no longer repeats the text ([`928fabe`](https://github.com/internetdata/sdk-python/commit/928fabeba78d5fba1dec5d7818369f1e00161201))
- A null anywhere in a lookup answer but a place's coordinates is refused ([`6eac4a8`](https://github.com/internetdata/sdk-python/commit/6eac4a825ca8b9de7256eb5fce309c6912dd4b10))
- Middleware: a base URL that names no lookup API is logged as an error ([`f728212`](https://github.com/internetdata/sdk-python/commit/f7282125488dfe555da3022739df71399aa9962d))
- A user and password in base_url are kept out of printed URLs and sign-in links ([`36dfd2a`](https://github.com/internetdata/sdk-python/commit/36dfd2ae6dacff620bf1aabb99367c2bf9953825))
- A download that cannot be fetched or read fails as a network error ([`0a83a9c`](https://github.com/internetdata/sdk-python/commit/0a83a9c15e8b457b1b20117602f3c9beb62785cd))

## 3.6.0 - 2026-12-24

### Features

- Middleware: a failed lookup and a missing key are logged ([`860e85d`](https://github.com/internetdata/sdk-python/commit/860e85d2d54eba8c806699f8070db411fa374021))
- Middleware: report a misspelled bound operator by its path ([`bff7f37`](https://github.com/internetdata/sdk-python/commit/bff7f371012e2d52e2e930219372927c71464bfb))

### Fixes

- Middleware: cut a long User-Agent to the 1,024 bytes the API reads ([`8a482cc`](https://github.com/internetdata/sdk-python/commit/8a482cc268b467188d8cf735b632bb538c919ed8))
- Middleware: a bound whose limit is no number is refused when built ([`6b3fbc3`](https://github.com/internetdata/sdk-python/commit/6b3fbc35d589cfab8800b08ac07dc1b36d34735e))
- Middleware: an any-of entry with no term matches nothing ([`5df2f50`](https://github.com/internetdata/sdk-python/commit/5df2f50a575eb179a55efe0cf262bcf2a8cf555f))
- Middleware: timeout=None and retries=None are the middleware's defaults ([`f9d3571`](https://github.com/internetdata/sdk-python/commit/f9d3571168b591fea187e662595c7c017a58419a))
- AsyncInternetData: serve one event loop after another, or several at once ([`cae8dee`](https://github.com/internetdata/sdk-python/commit/cae8dee51b2fbc61f5f9c2c033b262221a2708f7))
- Dependencies: floor certifi, h11, idna and anyio past their advisories ([`2b63ffd`](https://github.com/internetdata/sdk-python/commit/2b63ffd78123937b483268c86e939cbfedb849cc))
- Middleware: allow_bots sends the User-Agent of 8 more named crawlers ([`0f7b080`](https://github.com/internetdata/sdk-python/commit/0f7b08003c7e92a5cf0d7695de6dc72721174661))

## 3.5.1 - 2026-12-23

### Fixes

- README: with no key, a spent quota is the address's own ([`d42c4da`](https://github.com/internetdata/sdk-python/commit/d42c4da845e92a9a619e49c86efd3a7409e6efe1))
- Middleware: allow_bots remembers only a public address, under its canonical text ([`fb84db7`](https://github.com/internetdata/sdk-python/commit/fb84db7f358148e54f3479b85186021f32e855d5))
- Middleware: name a non-public or over-quota address without its zone ([`fb89601`](https://github.com/internetdata/sdk-python/commit/fb89601a600eb294a6ec33727a845d9dde5eda26))
- Middleware: warn of a non-public client address once, whatever the address ([`61f8ba9`](https://github.com/internetdata/sdk-python/commit/61f8ba9e2d48d00c61bb163234c30030ca8c7421))
- Zoned bogons: answer every one locally, under the text passed ([`c4badd3`](https://github.com/internetdata/sdk-python/commit/c4badd3d19ac285387d7b266ce7288c05f4d22df))
- Spec 2026.12.22.2: a spent quota, and is_tor as any Tor node ([`5474091`](https://github.com/internetdata/sdk-python/commit/5474091067be2774a379c76d894873fa46373dd6))
- Middleware: allow_bots sends the User-Agent of 14 more named crawlers ([`5ff4479`](https://github.com/internetdata/sdk-python/commit/5ff447930487dae9375aa9308c9cc33a1befe9d5))
- Spec 2026.12.22: the 429 for keyless lookups, and how sure a confidence is ([`9fe271f`](https://github.com/internetdata/sdk-python/commit/9fe271f44a372f4dfb1844760d485070cd707e82))
- Middleware: allow_bots sends the User-Agent of Klaviyo's crawler ([`ac2fe0b`](https://github.com/internetdata/sdk-python/commit/ac2fe0b8b1e658c104e6594571c7d06f86fc4029))
- Middleware: allow_bots sends the User-Agent of 6 more named crawlers ([`6743501`](https://github.com/internetdata/sdk-python/commit/6743501e8b8ac34cfc523db18c6c8fc4985763ed))
- Middleware: allow_bots sends the User-Agent of 6 more named crawlers ([`c13f03a`](https://github.com/internetdata/sdk-python/commit/c13f03ad09b5baf35b020f0faac615139b183884))
- Middleware: allow_bots sends the User-Agent of 7 more named crawlers ([`9c0d71e`](https://github.com/internetdata/sdk-python/commit/9c0d71eba0dee4611d9ca903d7558c7ef65ed298))
- Middleware: allow_bots sends the User-Agent of 2 more named crawlers ([`3689fa6`](https://github.com/internetdata/sdk-python/commit/3689fa6d9ce90123bba600113c32f0a664978368))
- Middleware: allow_bots sends the User-Agent of 4 more named crawlers ([`647453a`](https://github.com/internetdata/sdk-python/commit/647453acf155ce2899b42bf02ca71204990b5927))

## 3.5.0 - 2026-12-16

### Features

- Read the place an address's range serves: is_place and place ([`c3dbaf3`](https://github.com/internetdata/sdk-python/commit/c3dbaf31b91cc4136d2dc4bc16e4994117e1adfe))

### Fixes

- A capped answer's message says the organization's quota is used up ([`bd4952e`](https://github.com/internetdata/sdk-python/commit/bd4952ecb3246e9490d8b368afaa9afdbdb3040a))
- Spec 2026.12.16: IP Place's is_place and place, and a batch's user_agents reworded ([`e6c6a3c`](https://github.com/internetdata/sdk-python/commit/e6c6a3cb77bf7bbbb1e3bd1a9545b2a6b4e720c4))
- Middleware: allow_bots sends the User-Agent of 9 more named crawlers ([`63fbc76`](https://github.com/internetdata/sdk-python/commit/63fbc76ff4266401b976917e9e8dc03989ae942b))
- Middleware: allow_bots sends the User-Agent of 2 more named crawlers ([`5e414a0`](https://github.com/internetdata/sdk-python/commit/5e414a03586b4c7779b17a234cd33987a3eb3109))
- Spec 2026.12.14.2: what a paid plan answers, with no plan named ([`3c29459`](https://github.com/internetdata/sdk-python/commit/3c294590c013ed3032894f9606f8b1935a8b5441))
- Middleware: allow_bots sends the User-Agent of 5 more named crawlers ([`d7fb452`](https://github.com/internetdata/sdk-python/commit/d7fb452ae19e960e935f651f1379aeffb1d9026c))
- Spec 2026.12.14: an ISP proxy's medium confidence, reworded ([`39c632c`](https://github.com/internetdata/sdk-python/commit/39c632c69043a4d6e047087de2edee74fa918bbf))

## 3.4.3 - 2026-12-13

### Fixes

- Middleware: refuse a skip or a client-address selector that cannot be called where it is built ([`c3c78b3`](https://github.com/internetdata/sdk-python/commit/c3c78b395f7d4b78a2d3e778abb366707528a714))
- Refuse what is not an address, an AS or a domain before sending, and take ipaddress addresses in a batch ([`90cd9de`](https://github.com/internetdata/sdk-python/commit/90cd9de71d14f360743321d1d5436cf59bff0c77))
- Cache: one entry for every spelling of an IPv6 address ([`a16e298`](https://github.com/internetdata/sdk-python/commit/a16e2986e8c8560ccb57a90d4ad26a14272e1703))
- Read an optional member sent as null as absent on every call ([`d49f912`](https://github.com/internetdata/sdk-python/commit/d49f912c8303a371bd19e39339d21cf18b844ae7))
- Spec 2026.12.12.2: two response examples follow what the API answers ([`c6a07d2`](https://github.com/internetdata/sdk-python/commit/c6a07d23dc017beb267b12988df3b4026aea99bf))
- Middleware: allow_bots sends the User-Agent of 4 more named crawlers ([`9d47c1c`](https://github.com/internetdata/sdk-python/commit/9d47c1c91b6478be61f56d2d700fdc63fa0568b5))

## 3.4.2 - 2026-12-12

### Fixes

- Refuse a cache size or TTL no cache can keep where the client is built ([`36816b8`](https://github.com/internetdata/sdk-python/commit/36816b8575a5b14583ddc10c37b3eba72c939f87))

## 3.4.1 - 2026-12-12

### Fixes

- Middleware: refuse a retry count, an empty list and a non-mapping block condition where it is built ([`a4fc28b`](https://github.com/internetdata/sdk-python/commit/a4fc28b16ce23f84ca7e24c113a7478c2abc153d))
- Read a lowercase z in the usage window and a download's created, and refuse an ID of the wrong type ([`771bddb`](https://github.com/internetdata/sdk-python/commit/771bddb54b2e65eef35d741fd77ad2bae78f5a9a))
- Middleware: allow_bots sends the User-Agent of 7 more named crawlers ([`dab8708`](https://github.com/internetdata/sdk-python/commit/dab8708bb356180edacddf1910d7cc7255a695e3))

## 3.4.0 - 2026-12-11

### Features

- Read the domains an organization's IP ranges are listed under: ip_ranges.domains and a range's domain ([`78f4659`](https://github.com/internetdata/sdk-python/commit/78f4659c17f739c2e87e1021183838c7b7bd9783))
- Middleware: allow_bots sends the User-Agent of 9 more named crawlers ([`c581e67`](https://github.com/internetdata/sdk-python/commit/c581e6780064935351487cc692e069aa08f9f633))
- Five more crawler terms, and five more OAuth host test vectors ([`8b8c2f2`](https://github.com/internetdata/sdk-python/commit/8b8c2f2c68f15788b7bbdbc33c83629d7f1c15e0))
- Middleware: allow_bots sends the User-Agent of 5 more named crawlers ([`5cd5c3d`](https://github.com/internetdata/sdk-python/commit/5cd5c3dea6558ca7b2304f3664f29455521d23b5))

## 3.3.1 - 2026-12-08

### Fixes

- Middleware: allow_bots sends the User-Agent of 36 more named crawlers ([`b58d7bc`](https://github.com/internetdata/sdk-python/commit/b58d7bcc9f6fc05cf63f3180dd0358760ea03484))

## 3.3.0 - 2026-12-07

### Fixes

- Middleware: log a spent quota (429 quota_exceeded) once a minute ([`218eba6`](https://github.com/internetdata/sdk-python/commit/218eba6636202a039f380b4f803958debe1aa355))
- Spec 2026.12.06: is_pubproxy names its 90-day window; list and downloads document a 503 ([`01abaf1`](https://github.com/internetdata/sdk-python/commit/01abaf1570cdad4200c6b374cadd3f4105b1e85f))

## 3.2.0 - 2026-12-05

### Features

- Read whether an address is an ISP proxy: is_ispproxy and ispproxy ([`1cd5c6e`](https://github.com/internetdata/sdk-python/commit/1cd5c6e89dab969c12d6d95f001968260dcc1938))

### Fixes

- Docs: a free key answers the basics on its quota, and examples pass a key ([`0609c8c`](https://github.com/internetdata/sdk-python/commit/0609c8c544ff4174b21c203cb55f078047b1aadc))

## 3.1.0 - 2026-12-03

### Features

- Add reverse_ip, reverse_asn, reverse_ns, reverse_mx and a domain's company; deprecate hosted_domains and cohosted_domains ([`78007a1`](https://github.com/internetdata/sdk-python/commit/78007a10b83006213d797053687bb700763bdfcb))

## 3.0.0 - 2026-11-29

### Breaking changes

- A capped answer raises quota_exceeded with the answer as its result ([`fdc44ee`](https://github.com/internetdata/sdk-python/commit/fdc44eeec4cea980b69db033ee9cad874c94eb1a))
- Read a member an answer leaves out as None, and drop trial_expired ([`2963942`](https://github.com/internetdata/sdk-python/commit/296394285b9a8ed27f93109cce5965b2f3fbfd86))

### Fixes

- Spec 2026.11.29: cap_reached on every answer to a key, trial_expired is gone ([`832a3ae`](https://github.com/internetdata/sdk-python/commit/832a3ae3142cdbd7f4d435f5c15381d9efcb6c59))

## 2.24.0 - 2026-11-29

### Fixes

- Read a lookup answer without company and abuse ([`9c0b596`](https://github.com/internetdata/sdk-python/commit/9c0b596bc1555a7f26fb16877a7cef85db7b85df))
- README: what a lookup without a key answers ([`ec9528b`](https://github.com/internetdata/sdk-python/commit/ec9528bc44cdf6d2a93a5f7b671f3c0343cab4db))

## 2.23.0 - 2026-11-28

### Features

- Middleware: allow_bots sends only a crawler's User-Agent, at most four an address ([`295cfc9`](https://github.com/internetdata/sdk-python/commit/295cfc9bd3b4dabfd527ead3efba448391abbefa))

### Fixes

- Middleware: a condition on the verdict is no plan gap for a request that sent no agent ([`d694309`](https://github.com/internetdata/sdk-python/commit/d694309f74da33d3bd2d17bd08be8c1f2f01739d))
- Middleware: a bogon's answer reports no missing member ([`256a82a`](https://github.com/internetdata/sdk-python/commit/256a82a095cff34f4ca1ae970de1988a3322c3e9))
- Spec 2026.11.27: the free plan's trial is a window from the first keyed lookup ([`1180823`](https://github.com/internetdata/sdk-python/commit/118082338817ca824ed72726e8578fea2fffe585))

## 2.22.0 - 2026-11-27

### Fixes

- Read a keyless answer without the AS's type ([`a0e16fe`](https://github.com/internetdata/sdk-python/commit/a0e16fe4af916499005844e3592b17c011c2cb09))

## 2.21.0 - 2026-11-26

### Fixes

- Read a keyless answer without the bot, carrier, satellite and service flags ([`9797b59`](https://github.com/internetdata/sdk-python/commit/9797b5961bb5a5d8a49bcef98e9f6fae85aa5607))

## 2.20.0 - 2026-11-25

### Features

- Send a user agent with a lookup, and let a verified crawler through the middleware ([`b967cc8`](https://github.com/internetdata/sdk-python/commit/b967cc8ad644d2fcec9d0679bd6b1009b6a245c9))

### Fixes

- Re-pin the spec to 2026.11.25: each paid field's description reads "On a paid plan or the trial." ([`7cc8be0`](https://github.com/internetdata/sdk-python/commit/7cc8be09fc514c255cabaf74197a0f141c572fdf))

## 2.19.0 - 2026-11-24

### Features

- Match a block condition against any element of a list member ([`6eee9da`](https://github.com/internetdata/sdk-python/commit/6eee9dac40b0c32c146c23f1e30b7ae757604649))

### Fixes

- Re-pin the spec to 2026.11.23: refuse a seen day that is no full-date ([`410424e`](https://github.com/internetdata/sdk-python/commit/410424e8feecd4398785460a436e336e6ce56dd4))

## 2.18.1 - 2026-11-23

### Fixes

- Re-pin the spec to 2026.11.22: whose operator an unverified bot names ([`b01532f`](https://github.com/internetdata/sdk-python/commit/b01532ff5461314c248b5cc0baf54c9100287981))

## 2.18.0 - 2026-11-22

### Features

- Read whether a bot uses an address, and whose: is_bot and bot ([`1a2895c`](https://github.com/internetdata/sdk-python/commit/1a2895cdab09086413b3daf8b95dc19c557a730b))

## 2.17.0 - 2026-11-20

### Features

- Read a paid domain answer's hosting, co-hosted domains, home page, redirects and backlinks ([`31974e6`](https://github.com/internetdata/sdk-python/commit/31974e6a9e9fee129cc382504e63629b2366dc44))

## 2.16.0 - 2026-11-20

### Features

- Read a tier, standing, license type, format or outcome the API adds as served ([`6108dd1`](https://github.com/internetdata/sdk-python/commit/6108dd109ad26fc548718c4a77198f0848e1e2d4))

### Fixes

- Re-pin the spec to 2026.11.20: reworded descriptions, the free trial without a period ([`028a776`](https://github.com/internetdata/sdk-python/commit/028a776ae329a8d6df9b9cf83e32c75075592e7b))

## 2.15.2 - 2026-11-19

### Fixes

- Cache a spent trial's or a reached cap's answer for a minute at most ([`564ff88`](https://github.com/internetdata/sdk-python/commit/564ff88845497ffce3a502063e381cfc20c16aaf))

## 2.15.1 - 2026-11-18

### Fixes

- Re-pin the spec to 2026.11.17 as republished: KEY_OVER_HTTP on the account 403 ([`ad49d69`](https://github.com/internetdata/sdk-python/commit/ad49d69304f141337f3d73ba5f30a2ee606425de))

## 2.15.0 - 2026-11-17

### Features

- Read cap_reached on a paid answer past its overage cap ([`f1c7511`](https://github.com/internetdata/sdk-python/commit/f1c75114328f28c5d39abfb4e1a25c98bcaa6d96))

## 2.14.0 - 2026-11-16

### Features

- Read an AS's rank, neighbors and hosted domains, and the plan's name ([`d4efc9f`](https://github.com/internetdata/sdk-python/commit/d4efc9f89ba6869ec0b1070af5ced4b1287f9da4))

## 2.13.0 - 2026-11-15

### Features

- Read hosted_domains' 10 most popular domains ([`0bcedfc`](https://github.com/internetdata/sdk-python/commit/0bcedfce8ddcd4a9e48b52c6a7d3f8f6a9fb959e))

## 2.12.1 - 2026-11-14

### Fixes

- Re-pin the spec to 2026.11.13 as republished: the ip.lookup scope 403 ([`99e7319`](https://github.com/internetdata/sdk-python/commit/99e7319154c0b36f94571cba4d540464ba46f09d))

## 2.12.0 - 2026-11-14

### Features

- Add the framework middleware core ([`5ccfa93`](https://github.com/internetdata/sdk-python/commit/5ccfa939c8435a4dba6af3bd1710dc49b9d9a77c))

## 2.11.0 - 2026-11-13

### Features

- Re-pin the spec to 2026.11.13: the lookups and the entitlement ([`47bd0f3`](https://github.com/internetdata/sdk-python/commit/47bd0f3c1531efd004f6e1cc1b99fd5bc3fff9e4))
- Look up addresses, ASes and domains, on api.internetdata.io by default ([`56b3434`](https://github.com/internetdata/sdk-python/commit/56b343420d6f769306d98a36d4bd9887f54a592e))
- Name this library in every request's User-Agent ([`74d7001`](https://github.com/internetdata/sdk-python/commit/74d70013045309845102dcd80fa6bd31c147709c))
- Re-pin the spec: a detail object requires no member ([`75beb71`](https://github.com/internetdata/sdk-python/commit/75beb712c8c76d2a8541e51359ea44bfcb7715d6))
- Refuse a lookup of anything but an IP address before sending it ([`86da8e8`](https://github.com/internetdata/sdk-python/commit/86da8e884d645049deaf59b6cee01dad97183212))

## 2.10.1 - 2026-11-09

### Fixes

- Re-pin the spec to 2026.11.08: the token and revoke descriptions ([`29bc11a`](https://github.com/internetdata/sdk-python/commit/29bc11ac7a3861021b2ccd23293504c2d5556443))

## 2.10.0 - 2026-11-07

### Features

- Download a named build: download_url, download and download_bytes take build ([`a3b2622`](https://github.com/internetdata/sdk-python/commit/a3b262202a599036a5471f8a0973afb9b93de087))

## 2.9.6 - 2026-11-06

### Fixes

- End a device poll for a NaN lifetime, and once a wait hits the deadline ([`856adea`](https://github.com/internetdata/sdk-python/commit/856adea678d75c23ec24567500c1ac8975d2c6a0))

## 2.9.5 - 2026-11-06

### Fixes

- Re-pin the spec to 2026.11.05: the download's build parameter ([`e3d517c`](https://github.com/internetdata/sdk-python/commit/e3d517c301100738ea7f3082da4abf2dd89c3b1d))

## 2.9.4 - 2026-11-03

### Fixes

- Re-pin the spec to 2026.11.02: ID and IDs in its descriptions ([`3eb09a6`](https://github.com/internetdata/sdk-python/commit/3eb09a6c5c375560eaa3297d85053ab527d51ec8))
- Write ID and IDs in prose, never id or ids ([`6f2e980`](https://github.com/internetdata/sdk-python/commit/6f2e9804321aa68f2818fcc651f355adecf532bd))

## 2.9.3 - 2026-10-25

### Fixes

- Refuse a retry count that is not a whole number from 0 ([`5a29d59`](https://github.com/internetdata/sdk-python/commit/5a29d590e1c8a5396ec48a18c7c7813b1ef09f0c))
- Retry a database answer whose dates or members break the spec ([`496e1e1`](https://github.com/internetdata/sdk-python/commit/496e1e1fc11e15cc9d472d7f23651b52a99cb63c))

## 2.9.2 - 2026-10-21

### Fixes

- Re-pin the spec to 2026.10.21: a 403 for a refused address ([`0a1c67f`](https://github.com/internetdata/sdk-python/commit/0a1c67f54654cf3353d60a4e651c19790ffa48b1))

## 2.9.1 - 2026-10-18

### Fixes

- Re-pin the spec to 2026.10.18: client_id_issued_at is int64 ([`8469fd7`](https://github.com/internetdata/sdk-python/commit/8469fd70636255c8d2f24f9984ee7854d600d968))

## 2.9.0 - 2026-10-18

### Features

- Add oauth.register, for RFC 7591 dynamic client registration ([`5b107e1`](https://github.com/internetdata/sdk-python/commit/5b107e12907ec5cb58eaeb7ff4e0d48a023330ca))

## 2.8.0 - 2026-10-17

### Features

- Re-pin the spec to 2026.10.16: dynamic client registration ([`f5844ce`](https://github.com/internetdata/sdk-python/commit/f5844cef95abc21e261c42695512a9ae3e57f001))

## 2.7.5 - 2026-10-16

### Fixes

- Retry a database answer whose member has the wrong type ([`b800390`](https://github.com/internetdata/sdk-python/commit/b800390f6f5d2c4ebaa4c518fa47e132093a15d9))

## 2.7.4 - 2026-10-16

### Fixes

- Re-pin the spec to 2026.10.15: three descriptions in US spelling ([`a91d87c`](https://github.com/internetdata/sdk-python/commit/a91d87c2032980cb1900b3d91782963656d0a960))
- Drop every trailing slash from the base URL, and refuse a key outside ASCII ([`8c75289`](https://github.com/internetdata/sdk-python/commit/8c75289e48cb40e05d63ffb21a9866ed7dbc7b9f))

## 2.7.3 - 2026-10-13

### Fixes

- Re-pin the spec to 2026.10.13: Open databases come with a license ([`56c0eb8`](https://github.com/internetdata/sdk-python/commit/56c0eb82adcaa594c1cb48e4aa326842cbf4489c))

## 2.7.2 - 2026-10-12

### Fixes

- Read Retry-After as whole seconds or an HTTP date, nothing else ([`60fb07c`](https://github.com/internetdata/sdk-python/commit/60fb07ce9bc3606d59c15a73a3da8dc2516313a6))
- Trim the API key, and refuse one holding a control character ([`ef12b72`](https://github.com/internetdata/sdk-python/commit/ef12b72bf154034ebb78d52fca105f42cdfdcc83))
- Fail an answer missing what it must hold, and classify a 4xx by status ([`0a6c327`](https://github.com/internetdata/sdk-python/commit/0a6c3275277a0391e63af6ac3d05f95ff58b8d2d))

## 2.7.1 - 2026-10-10

### Fixes

- Re-pin the spec to 2026.10.09: rotating a key needs apikeys.reveal ([`b4fe760`](https://github.com/internetdata/sdk-python/commit/b4fe7609aae6f68ab1e3fc15f25cdd507ccfc410))

## 2.7.0 - 2026-10-09

### Features

- Re-pin the spec to 2026.10.08, adding the Open databases' open flag ([`3df886d`](https://github.com/internetdata/sdk-python/commit/3df886df5444af30fb0299ccbd3d83ebaea61b6b))

## 2.6.2 - 2026-10-04

### Fixes

- Re-pin the spec to 2026.10.03: metadata needs no license ([`9090358`](https://github.com/internetdata/sdk-python/commit/909035886065bde6b826726c6a8b585012f6692b))

## 2.6.1 - 2026-09-30

### Fixes

- Bound the poll's wait, a long Retry-After and a timeout past 292 years ([`4475521`](https://github.com/internetdata/sdk-python/commit/4475521e926427265242b126b89f28971ad7f634))

## 2.6.0 - 2026-09-29

### Features

- Add the authorization code sign-in, with PKCE ([`61c8ac2`](https://github.com/internetdata/sdk-python/commit/61c8ac22fc84753b44e9accd2a4009ad26601e25))

## 2.5.0 - 2026-09-27

### Features

- Re-pin the spec to 2026.09.26, adding its evaluation-sample fields ([`5b9d017`](https://github.com/internetdata/sdk-python/commit/5b9d017980ee9748a64e8940103418e612df567e))

## 2.4.1 - 2026-09-22

### Fixes

- Stop explaining in the docs how a private database is hidden ([`fd9463a`](https://github.com/internetdata/sdk-python/commit/fd9463a130518311105027e1c87b535069429590))
