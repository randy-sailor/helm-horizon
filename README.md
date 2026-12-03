# Helm & Horizon

A monthly market briefing for yacht industry leaders — brokers, dealers, and builders.
Published at [thehelmandhorizon.com](https://thehelmandhorizon.com).

Every figure in every edition is cited to a primary source: NMMA retail data, SEC filings and
earnings calls from MarineMax (NYSE: HZO), Brunswick (NYSE: BC), and OneWater Marine (NASDAQ: ONEW),
Boat International's order book, and charter and insurance market reporting.

## Stack

Static HTML, CSS, and vanilla JavaScript. No build step, no framework, no dependencies.
Hosted on Vercel; `vercel.json` handles clean URLs, cache headers, and CSP.

Because there is no build step, `base.css` and `site.js` have no content hash in their
filenames, so they are served `max-age=0, must-revalidate` (cheap 304s, and edits go live
immediately). Only `/assets/img/` is cached immutably for a year — rename an image rather than
replacing it in place.

The HTML references them as `base.css?v=2` and `site.js?v=2`. That query string is a cache key,
added because the site originally served these files `immutable, max-age=31536000`: browsers
that loaded the site before the header was corrected had them pinned for a year and would not
revalidate. **If you ever change either file in a way that must reach returning visitors
immediately, bump the number in all six HTML pages.** Vercel matches header rules on the path,
so the `must-revalidate` rule still applies with a query string attached.

## Layout

```
index.html                     Home — current edition lede and recent issues
editions/september-2026.html   Full edition, one file per issue
archive.html                   All editions with PDF downloads
about.html                     Masthead, methodology, sourcing standards
subscribe.html                 Email list signup
submit.html                    Reader submissions for "Voices from the Field"
assets/base.css                Design system and all page styles
assets/site.js                 Mobile nav, scroll reveal, form handling
assets/img/                    WebP imagery
pdf/                           PDF companion for each edition
confirmed.html                 Landing page after a successful confirmation
confirm-failed.html            Landing page for a bad or expired link
api/subscribe.js               Creates a pending contact, sends the confirm link
api/confirm.js                 Verifies the link and activates the contact
api/submit.js                  Emails a reader submission to the editor
api/_lib.js                    Shared validation, guards, signing, Resend client
api/_email.js                  Branded HTML + plain-text email templates
tools/build-edition-email.js   Turns an edition page into a branded email
emails/                        Generated email editions, for Resend Broadcasts
content/editions/*.json        The editions themselves — source of truth
tools/                         Draft, validate, render, and compare editions
.github/workflows/             Monthly drafting, and edition validation on every PR
docs/email-setup.md            Resend + ImprovMX DNS and configuration
```

## Design system

Defined as custom properties at the top of `assets/base.css`.

| Token | Value | Use |
| --- | --- | --- |
| `--navy` | `#0b2a4a` | Primary brand |
| `--navy-deep` | `#06192e` | Masthead, dark sections |
| `--gold` | `#c9a55a` | Accent, rules, CTAs |
| `--paper` | `#f7f5f0` | Page background |
| `--ink` | `#14202c` | Body text |

Type is Zodiak (display) and Satoshi (body), served from Fontshare.

## Adding an edition

An edition is **data first**. `content/editions/<slug>.json` is the source of truth;
the page in `editions/` is generated from it and should not be hand-edited, because
the next render will overwrite it.

```
content/editions/<slug>.json   The edition — the only file you edit by hand
tools/draft_edition.py         Researches a month and writes that JSON
tools/validate_edition.py      Refuses an edition that breaks the standard
tools/render_html.py           JSON -> the page, plus index/archive/sitemap/vercel
tools/render_pdf.py            JSON -> the PDF companion in pdf/
tools/compare_editions.py      Proves a render matches what is already published
tools/build-edition-email.js   Page -> branded email for a Resend Broadcast
```

### The monthly cycle

On the first Thursday of each month, `.github/workflows/draft-edition.yml`
researches the *following* month, validates the result, renders it, and opens a
pull request on `edition/<slug>`. It never publishes and it never emails anyone —
a person reads the draft, corrects it, and merges. Two guards keep it honest:
cron cannot express "first Thursday", so it fires weekly and skips the other
three; and it skips any month that already exists in `content/editions/`.

Run it by hand from the Actions tab. `provider: stub` exercises the whole path
without a model, a key, or any cost — useful when changing the workflow itself.

A research call takes ten to fifteen minutes and cannot be replayed — the web
has moved on by the next one — so the run prints `stop_reason` and the output
tokens it spent, and uploads the draft as an artifact the moment it exists.
`--max-tokens` is an **output** budget and thinking is paid out of it alongside
the prose; the default is 64,000 against a model maximum of 128,000. October's
third attempt spent eleven minutes and stopped dead at 32,000 with nothing
written, which is why the run now says what it used rather than leaving the next
person to guess.

The drafter reads its own output back before writing it. Structured outputs
cannot express "at least 400 characters" — `minLength` and `minItems` are not
supported constraints — so the schema is unable to refuse a required string
reading `Placeholder`, and the model has written exactly that into both risk
panels twice, with every other field of the edition complete. When a field comes
back as a stub the drafter asks again for **that field only**, up to twice, with
the research still in context; a draft it still will not finish is written out
anyway, with the unfinished fields named, so a month's research is never thrown
away over one section.

The same check keeps the company profile rotating. October, November and the
first December draft all profiled MasterCraft — under two spellings — because
nothing told the model what it had already covered. The brief now lists every
company profiled in the last six issues and says none may be repeated, and the
drafter checks the result: a repeat, matched by ticker or by name with its
corporate suffix removed, goes back through the repair round like any
unfinished section. Change the window with `PROFILE_ROTATION` in
`tools/draft_edition.py`. Hand-written profiles are not checked; this binds the
drafter, not the editor.

A long search stops at the server's tool-iteration limit with
`stop_reason: pause_turn` — no text, no error, an unfinished turn — and the
drafter resumes it up to four times. Resuming takes two things, and each one
cost a run to learn: the original exchange re-sent verbatim (no "continue"
message; the trailing tool-use block is the cue), **and** the `container` id the
paused turn reported, because the tool uses it trails are still pending inside
the server's container. A resume missing either is refused.

### By hand

```bash
python3 tools/draft_edition.py --month 2026-11        # research and write the JSON
python3 tools/validate_edition.py content/editions/november-2026.json
python3 tools/render_html.py content/editions/november-2026.json
python3 tools/render_pdf.py content/editions/november-2026.json
```

The HTML render writes `editions/<slug>.html` and updates `index.html`,
`archive.html`, `sitemap.xml`, and the `/latest` redirect in `vercel.json` in the
same run. The PDF render writes `pdf/Helm_Horizon_<Month><Year>.pdf` — the
filename comes from the same function the page's download link uses, so the two
cannot drift apart.

The PDF needs `reportlab` (`pip install 'reportlab~=5.0'`); nothing else in the
pipeline has a dependency. Zodiak and Satoshi are served to browsers from
Fontshare and are not in this repository, so the PDF substitutes the best sans
installed on the machine — `python3 tools/render_pdf.py --fonts` says which. When
only ReportLab's built-in Helvetica is available it cannot draw a minus sign or an
arrow, so `−7%` and `118 → 83` are transliterated to `-7%` and `118 -> 83` rather
than printed as black boxes.

Then build the email edition and paste it into a Resend Broadcast:

```bash
node tools/build-edition-email.js editions/<slug>.html
```

It writes `emails/<slug>.html` and fails loudly if any heading, paragraph, list
item, or source link from the article did not survive the conversion. See
[`docs/email-setup.md`](docs/email-setup.md).

### The editorial standard, enforced

`validate_edition.py` runs in CI and exits non-zero on any of these:

* a figure with no source, or a source that is not `https://`
* a link that returns 404 or 410, or whose host does not resolve
* anything other than exactly three action steps
* an edition number that duplicates another, or leaves a gap in the archive
* a `voices[]` entry whose `permission_to_quote` is not `true`
* prose left as a placeholder — `Placeholder`, `TBD`, `Lorem ipsum`, `N/A` and the like
* a citation to a reserved example domain (`example.com`, `.test`, `.invalid`, `localhost`)
* a risk or action body under 80 characters, which is a stub rather than an assessment

The last three were added after October's first real draft passed every
structural rule and still shipped two risk panels reading `Placeholder`, cited
to `example.com` — a non-empty string, an `https` URL, and a domain that
answers 200. Structure was never what was wrong with it.

The `permission_to_quote` rule is why quotes are never drafted. `draft_edition.py` always writes
`voices: []`; a reader's words go in by hand, after a person has confirmed they
may be published. Both renderers refuse an uncleared quote outright, so skipping
the validator does not get one printed.

### What the render touches besides the edition page

`render_html.py` regenerates everything on the site that names a particular
issue, not just the links: the hero headline, lede and gold button; the "By the
numbers" figures; the featured-story trailer and its rail; the archive strips on
the home and subscribe pages; and the "Current issue" and "Download PDF" links
and the data-as-of line in every page's footer.

The data-as-of line is found by its place in the footer, not by its wording —
it is the model's free text. Matching the words "Data as of" held until the
first December draft wrote "Data verified to 5 November … closed before
OneWater Marine's fiscal fourth-quarter release"; nothing matched it again, and
the published December issue, built on that release, went out under it. Six
other pages had never had their line rewritten at all, and said "late July /
early August" until December.

It did not always. October published with a gold button reading **"Read the
September issue"**, September's figures under an October heading, September's
featured story, five pages whose footers still pointed at September — and a card
headed "Vol. 1, No. 9 · September 2026" whose "Read online" link had been
rewritten to October, because the old updater replaced the outgoing slug
everywhere in the file. September was unreachable from the front page.

Each card's links are now derived from that card's own volume line, and the
strips are *retargeted* rather than rebuilt from `content/editions/`, because the
earliest issues predate that directory and exist only as a card and a PDF —
regenerating from disk would drop them off the site.

`tools/test_validate_edition.py`, `tools/test_draft_edition.py`,
`tools/test_render_html.py`, and `tools/test_render_pdf.py` prove those refusals
still fire — a validator that
cannot fail would wave everything through. The PDF test also asserts that every
cited URL survives as a clickable link annotation, because a citation that
silently stopped being a link still looks correct on the page.

### Repository settings the workflow needs

`ANTHROPIC_API_KEY` as a repository secret (Settings → Secrets and variables →
Actions). Nothing else in the pipeline needs credentials, and nothing in this
repository may contain them.

**Settings → Actions → General → Workflow permissions → Allow GitHub Actions to
create and approve pull requests.** Off by default, and without it the drafting
workflow can commit and push the draft but cannot open the pull request:

```
pull request create failed: GraphQL: GitHub Actions is not permitted
to create or approve pull requests (createPullRequest)
```

The workflow treats that as a warning rather than a failure — the month's work
is already on `edition/<slug>`, so it writes a link to the run summary and a
person opens the pull request by hand. Ticking the box removes that step. Any
*other* failure to open the pull request still fails the run loudly.

## Forms

`assets/site.js` reads `data-hh-form` and `data-endpoint` on each form and POSTs JSON to that
endpoint. Both forms now point at same-origin Vercel functions in `api/`:

| Form | Endpoint | What it does |
| --- | --- | --- |
| Subscribe (`index.html`, `subscribe.html`) | `/api/subscribe` | Creates a pending contact and emails a confirmation link |
| Contribute (`submit.html`) | `/api/submit` | Emails the outlook to the editor via Resend |

Both require environment variables to be set in Vercel — see
[`docs/email-setup.md`](docs/email-setup.md). Until they are, the endpoints return a 500 with a
readable message rather than failing silently.

### Abuse and privacy

Both routes send email on an unauthenticated request, so both are guarded:

* **Same-origin only, including scripts.** A request with no `Origin` and no `Referer` is
  refused. Browsers attach `Origin` to every POST, so anything arriving without one is a
  script — and previously those were the only callers the guard let through. `Referer` is
  accepted as a fallback for the proxies that strip `Origin`, and `Sec-Fetch-Site` is
  honoured where the browser sends it.
* **Rate limited.** Five signups and three submissions per caller per ten minutes, answered
  with a 429 and a `Retry-After`. The counters live in memory, so the ceiling is per warm
  instance rather than per deployment — a speed bump, not a wall. It is what is available
  without adding a datastore, and it turns a trivial flood into an expensive one. If abuse
  ever justifies the dependency, swap in Vercel KV behind `rateLimit()` in `api/_lib.js`.
* **No subscriber enumeration.** An address already on the list gets byte-for-byte the same
  reply, and the same confirmation email, as one that is not — so the endpoint cannot be
  used to ask whether a given person subscribes. An already-confirmed contact is never
  rewritten, so re-entering an address still cannot unsubscribe anyone.

`node tools/test-api.js` proves all of it without a network or a key, and runs in CI on
every change to `api/`.

Because the endpoints are same-origin, the `connect-src 'self'` CSP in `vercel.json` needs no
change. If you ever swap in a third-party endpoint (Mailchimp, ConvertKit, Formspree), it will
be **blocked by the browser** until you add that provider's origin to `connect-src`.

If `data-endpoint` is set back to a value beginning with `REPLACE`, the form falls back to a
`mailto:` handoff. That path is a last resort: it depends on the visitor having a working mail
client, and it refuses submissions over ~1,800 characters because mail clients truncate long
`mailto:` URLs.

The functions have no npm dependencies — they use the Node runtime's global `fetch`, so the
project still has no build step and no `package.json`.

## Local development

```bash
npx serve . -l 3000
```

`serve` resolves extensionless paths the same way Vercel's `cleanUrls` does, so local URLs
match production.
