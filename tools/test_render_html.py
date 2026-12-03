#!/usr/bin/env python3
"""Prove the site's shared pages actually follow the current issue.

    python3 tools/test_render_html.py

There was no test here, and the pages rotted exactly where nobody was looking.
October published with a gold button reading "Read the September issue", a "By
the numbers" panel full of September's figures under an October heading, a
featured story that was still September's, and five pages whose footers pointed
at the previous issue. Worst of all, the card headed "Vol. 1, No. 9 · September
2026" had its "Read online" link rewritten to October, so September was
unreachable from the front page.

Every check below is one of those defects, written so it fails if it returns.
"""
import glob
import json
import os
import re
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render_html as R  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
failures = []


def check(desc, ok, detail=''):
    print('%-5s %s%s' % ('PASS' if ok else 'FAIL', desc, ('  — %s' % detail) if detail else ''))
    if not ok:
        failures.append(desc)


MONTHS = ('january february march april may june july august september october '
          'november december').split()

CARD = re.compile(r'<article class="card[^"]*">.*?</article>', re.S)
CARD_VOL = re.compile(r'Vol\. \d+, No\. \d+ &middot; ([A-Za-z]+) (\d{4})')


def hero_lede(page):
    m = re.search(r'<p class="hero__lede">(.*?)</p>', page, re.S)
    return m.group(1) if m else ''


def footer_date(page):
    m = R.FOOTER_DATE.search(page)
    return m.group(2).strip() if m else None


def edition(number, month, year=2026, headline=None):
    """A minimal edition, shaped like the real thing."""
    slug = '%s-%d' % (month.lower(), year)
    return {
        'volume': 1, 'number': number, 'month': '%s %d' % (month, year), 'slug': slug,
        'published': '%d-%02d-01' % (year, MONTHS.index(month.lower()) + 1),
        'headline': headline or 'Headline for %s' % month,
        'dek': 'The dek for %s, which is what the hero lede should say.' % month,
        'description': 'd', 'hero': {'image': '/assets/img/x.webp', 'alt': 'a'},
        'from_the_desk': ['p'],
        'featured': {
            'title': '%s Feature Title' % month,
            'sections': [{'heading': 'The %s section heading' % month,
                          'body': ['First %s paragraph.' % month,
                                   'Second %s paragraph.' % month,
                                   'Third %s paragraph.' % month]}],
            'takeaway': {'eyebrow': 'Key takeaway', 'body': 'b'},
        },
        'indicators': [
            {'region': 'us', 'label': 'Retail unit sales, rolling twelve months to April',
             'value': '214,292 units · −7.1%', 'source': {'title': 't', 'url': 'https://e.gov'}},
            {'region': 'us', 'label': 'Second indicator, some qualifier',
             'value': '89.4 · steady', 'source': {'title': 't', 'url': 'https://e.gov'}},
        ],
        'risks': [], 'actions': [], 'voices': [], 'voices_intro': [],
        'profile': {'company': 'C', 'ticker': '', 'dek': 'd', 'sections': []},
        'colophon': 'c', 'data_as_of': 'Data as of late %s 2026.' % month,
    }


# ------------------------------------------------------ the pieces, in isolation

# Numbered above every issue on disk, so they are always the newest on the
# real pages these tests start from. Hard-coding 9 and 10 held only while
# October was the newest real issue: November pushed August out of the strip
# and one check went red, then December left no September in the strip at all
# and three more did. The page checks must not depend on how far the archive
# has got.
TOP = max([json.load(open(f, encoding='utf-8')).get('number', 0)
           for f in glob.glob(os.path.join(ROOT, 'content', 'editions', '*.json'))] or [0])
sep, oct_ = edition(TOP + 1, 'September'), edition(TOP + 2, 'October')

# str.capitalize() lowercases everything after the first letter, which turned
# "rolling twelve months to April" into "...to april" on the live page.
check('sentence-casing does not lowercase the words after the first',
      R._sentence('rolling twelve months to April') == 'Rolling twelve months to April.',
      R._sentence('rolling twelve months to April'))
check('an already-terminated fragment does not gain a second full stop',
      R._sentence('Unchanged.') == 'Unchanged.', R._sentence('Unchanged.'))
check('an empty qualifier stays empty', R._sentence('   ') == '')

cells = R.number_cells(oct_)
check('a figure cell leads with the figure', '214,292 units' in cells)
check('a figure cell bolds the subject, not the whole label',
      '<strong>Retail unit sales</strong>' in cells,
      re.search(r'<strong>[^<]*</strong>', cells).group(0))
check('the label qualifier and the rest of the value become the small print',
      'Rolling twelve months to April. −7.1%.' in cells)
check('only as many cells as the design has slots', cells.count('numbers__cell') == 2)

body = R.feature_body(oct_)
check('the featured trailer uses the issue\'s own first section',
      'The October section heading' in body and 'First October paragraph.' in body)
check('the trailer is a trailer, not the whole article',
      'Third October paragraph.' not in body)
check('the trailer\'s button points at this issue',
      'href="/editions/october-2026"' in body)

rail = R.keylist(oct_)
check('the rail drops the label qualifier to fit',
      '<strong>Retail unit sales</strong>' in rail and 'rolling twelve' not in rail)

# The footer's data line, found by where it sits and not by what it says. The
# first December draft wrote "Data verified to 5 November ... closed before
# OneWater Marine's fiscal fourth-quarter release"; nothing ever matched it
# again, and the issue built on that release was published under it.
FOOT = ('        <div class="footer__legal">\n'
        '          <span>&copy; <span data-year>2026</span> The Walton Group, Inc. '
        'All rights reserved.</span>\n'
        '          <span>%s</span>\n'
        '        </div>\n')
stale = FOOT % ('Data verified to 5 November 2026. This issue closed before '
                'OneWater Marine&#x27;s fiscal fourth-quarter release.')
fixed = R.data_date_line(stale, oct_)
check('a data line in other words is still replaced',
      footer_date(fixed) == 'Data as of late October 2026.', footer_date(fixed))
check('the copyright beside it is left alone',
      '<span>&copy; <span data-year>2026</span> The Walton Group, Inc. All rights reserved.</span>'
      in fixed)
check('rewriting the data line twice changes nothing',
      R.data_date_line(fixed, oct_) == fixed)

# data_as_of is written by the model. A backslash in a replacement string is a
# group reference to re.sub; set as text, it is just a backslash.
odd = dict(oct_, data_as_of=r'Data as of \1 November, \g<0> and all.')
check('a backslash in the data line is printed, not interpreted',
      footer_date(R.data_date_line(FOOT % 'x', odd)) == r'Data as of \1 November, \g&lt;0&gt; and all.',
      footer_date(R.data_date_line(FOOT % 'x', odd)))

bare = ('<div class="footer__legal">\n  <span>&copy; <span data-year>2026</span> '
        'All rights reserved.</span>\n</div>\n<p><span>keep me</span></p>\n')
check('a footer with no data line is left as it is',
      R.data_date_line(bare, oct_) == bare)


# --------------------------------------------- the pages, against real markup

work = tempfile.mkdtemp()
try:
    for name in ('index.html', 'archive.html', 'subscribe.html', 'confirmed.html',
                 'about.html', 'submit.html'):
        shutil.copy(os.path.join(ROOT, name), os.path.join(work, name))
    here = os.getcwd()
    os.chdir(work)

    # Render September first and insist the page is *wholly* September before
    # moving to October. Without this the checks below would pass against a
    # renderer that never touches the button or the lede, because the fixture
    # copied off disk already says October.
    R.update_index(sep)
    stepped = open('index.html', encoding='utf-8').read()
    check('rendering an issue rewrites the button to that issue',
          'Read the September issue' in stepped and 'Read the October issue' not in stepped)
    check('rendering an issue rewrites the lede to that issue',
          'The dek for September' in hero_lede(stepped)
          and 'October' not in hero_lede(stepped))
    check('rendering an issue rewrites the featured story to that issue',
          'September Feature Title' in stepped and 'October Feature Title' not in stepped)

    R.update_index(oct_)
    page = open('index.html', encoding='utf-8').read()

    # The defect the reader saw first.
    check('the gold button names the issue it links to',
          '<a class="btn btn--gold" href="/editions/october-2026">Read the October issue</a>'
          in page)
    check('no page still offers the previous issue by name',
          'Read the September issue' not in page)

    # The lede itself, not the whole page: September's archive card rightly
    # carries September's dek, and asserting it appeared nowhere made this
    # check fail on a correct page.
    check('the hero lede is this issue\'s dek',
          'The dek for October' in hero_lede(page) and 'September' not in hero_lede(page),
          hero_lede(page).strip()[:70])
    check('the hero headline is this issue\'s', 'Headline for October' in page)
    check('the numbers panel is this issue\'s figures',
          'By the numbers &mdash; October 2026' in page and '214,292 units' in page)
    check('the featured story is this issue\'s',
          'October Feature Title' in page and 'First October paragraph.' in page
          and 'September Feature Title' not in page)
    check('the colophon carries this issue\'s data date',
          footer_date(page) == 'Data as of late October 2026.', footer_date(page))

    # The one that took September off the site: a card kept its own heading while
    # its links were rewritten to the newest issue.
    mismatched = []
    for card in CARD.findall(page):
        v = CARD_VOL.search(card)
        if not v:
            continue
        slug = '%s-%s' % (v.group(1).lower(), v.group(2))
        for href in re.findall(r'href="/editions/([a-z]+-\d{4})"', card):
            if href != slug:
                mismatched.append('%s card -> %s' % (slug, href))
    check('every archive card links to its own issue, not the newest',
          not mismatched, '; '.join(mismatched))

    check('the newest issue leads the archive strip',
          page.index('October 2026</p>') < page.index('September 2026</p>'))

    # The earliest issues predate content/editions/ and exist only as a card and
    # a PDF. An earlier version of this rebuilt the strip from the JSON on disk,
    # which dropped them off the site; it retargets the existing cards instead.
    #
    # Asserted against a strip built here, not against whichever months happen
    # to be in the live index.html. The first version looked for "August 2026"
    # on the rendered page and passed only while August was still inside the
    # three-card window — then failed the moment November's draft pushed it out,
    # which is the strip working as designed, not a regression.
    strip = (R.archive_card(edition(9, 'September'))
             + R.archive_card(edition(8, 'August')))
    kept = R.refresh_cards(strip, edition(10, 'October'), limit=3)
    present = [m for m in ('October', 'September', 'August') if '%s 2026' % m in kept]
    check('an issue with no JSON on disk keeps its card',
          present == ['October', 'September', 'August'], str(present))
    check('the newest issue is added to the strip, not appended',
          kept.index('October 2026') < kept.index('September 2026'))
    check('the strip shows no more cards than it has room for',
          R.refresh_cards(strip, edition(10, 'October'), limit=2).count('<article') == 2,
          str(R.refresh_cards(strip, edition(10, 'October'), limit=2).count('<article')))

    # Every page carries these, and only index.html was ever updated.
    for name in ('confirmed.html', 'about.html', 'submit.html', 'subscribe.html'):
        text = open(name, encoding='utf-8').read()
        text = R.current_issue_links(text, oct_)
        open(name, 'w', encoding='utf-8').write(text)
        check('%s points at the current issue' % name,
              '/editions/october-2026">Current issue' in text
              and '/editions/september-2026">Current issue' not in text)
        # Six pages said "late July / early August" into December, because only
        # index.html ever had its date line rewritten.
        check('%s carries the current data date' % name,
              footer_date(text) == 'Data as of late October 2026.', footer_date(text))

    check('the confirmation page stops promoting the old issue by name',
          'Read the October issue' in open('confirmed.html', encoding='utf-8').read())

    # Both issues, so the order is the sampler's doing and not whatever happens
    # to be live: with December on the real page, September was not there at
    # all and this check crashed rather than failed.
    R.update_sampler(sep)
    R.update_sampler(oct_)
    sampler = open('subscribe.html', encoding='utf-8').read()
    check('the subscribe sampler leads with the newest issue',
          sampler.index('October 2026</p>') < sampler.index('September 2026</p>'))
    check('the sampler keeps its own card styling',
          '<article class="card">' in sampler)

    # Running the renderer twice must not compound. A generated region that
    # re-matches its own output would double or drift on every publication.
    before = open('index.html', encoding='utf-8').read()
    R.update_index(oct_)
    check('re-rendering the same issue changes nothing',
          open('index.html', encoding='utf-8').read() == before)
finally:
    os.chdir(here)
    shutil.rmtree(work, ignore_errors=True)


print('\n%s' % ('all checks passed' if not failures
                else '%d FAILED: %s' % (len(failures), '; '.join(failures))))
sys.exit(1 if failures else 0)
