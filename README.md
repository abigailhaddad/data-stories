# data-stories

The site for **Federal Data Stories**, an email list (Buttondown, username `abigailhaddad`) whose subscribers pick
topics: https://data-stories.abigailhaddad.com

The home page has a card per topic and a sign-up form with a checkbox per topic. Topics that have their own site
(J&A digest, RFP Watch, Regulations.gov weekly, OTA Watch) are linked, with their feeds. The
rest are archived here: a page per topic listing its editions newest first, a page per edition, an RSS 2.0 feed
per topic and one feed for all of them.

## Where the editions come from

Three public pipeline repos commit every edition they actually send:

| repo | slugs |
|---|---|
| [usajobs-weekly](https://github.com/abigailhaddad/usajobs-weekly) | `senior-tech`, `spc`, `weird`, `short`, `edits` |
| [tracker-weekly](https://github.com/abigailhaddad/tracker-weekly) | `jones-act`, `pra` |
| [opm_ehri_data-1](https://github.com/abigailhaddad/opm_ehri_data-1) (fork of Impact-Map/opm_ehri_data) | `opm` (monthly) |
| eeoc-digest (private; the deploy workflow checks out only `posts/` and `methods/` with a read-only deploy key, secret `EEOC_DIGEST_DEPLOY_KEY`) | `eeoc` |
| [opm-cba-archive](https://github.com/abigailhaddad/opm-cba-archive) | `cba` |
| [oira-meetings](https://github.com/abigailhaddad/oira-meetings) | `oira` |
| [dod](https://github.com/abigailhaddad/dod) | `dod` |
| [boards-weekly](https://github.com/abigailhaddad/boards-weekly) | `boards` |

### The contract

* Path: `posts/<slug>/<YYYY-MM-DD>.md` at the repo root, on `main`. The date is the Monday the week starts, or, for a
  monthly topic (`cadence="monthly"` in `topics.py`; only `opm`), the first of the month the edition is about.
* The file starts with front matter, then the email body in Markdown exactly as emailed (without the subject):

  ```
  ---
  topic: "Senior tech jobs"
  slug: senior-tech
  week: 2026-11-16
  subject: "Senior federal tech jobs: week of November 16–22, 2026 (86)"
  sent_at: 2026-11-23T15:02:11Z
  ---
  <body>
  ```

  `topic` and `subject` are JSON strings (written with `json.dumps`); `week` and `slug` are bare; `sent_at` is ISO
  8601 with a time zone.
* `topic` must be the slug's Buttondown tag name exactly (see `src/data_stories/topics.py`), `slug` must be the
  folder name, `week` must be the file name and a Monday (the 1st of a month for a monthly topic), and the subject must not start with `[Example]`.
* A post that breaks any of these stops the build and the deploy, with every problem listed; nothing is skipped.
  The site stays as it was until the post is fixed.
* Only real sends belong in `posts/`. The site publishes whatever is there.

### When the site rebuilds

`.github/workflows/deploy.yml` runs daily at 23:15 UTC, on every push to `main`, by hand (workflow_dispatch), and on
any `repository_dispatch` event, for example:

    gh api repos/abigailhaddad/data-stories/dispatches -f event_type=posts-updated

The pipelines push with the built-in `GITHUB_TOKEN`, which can't start workflows in another repo, so without a
dispatch a new post appears at the next daily run.

## Building

    uv sync
    uv run python -m data_stories.build --posts ../usajobs-weekly/posts --posts ../tracker-weekly/posts --out dist
    uv run python scripts/check_site.py dist --external
    uv run pytest

`check_site.py` checks that every internal link and `#fragment` on every page resolves to a built file, that every
feed parses as RSS 2.0 (ElementTree and feedparser) with absolute links and no active HTML, and, with `--external`,
that every external link on the home page answers 200.

Deployed to Cloudflare Pages (project `data-stories`) with wrangler 4.42.0; the repo secrets are
`CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID`.

## How it handles the Markdown

CommonMark (markdown-it-py) with raw HTML turned off, so any HTML in an email shows as text. `javascript:`,
`vbscript:`, `file:` and non-image `data:` links are dropped by markdown-it. Every link and image is made absolute
against the edition's URL, on the page and in the feeds.

## Weaknesses

* Topic descriptions are copied from Buttondown's `public_description` into `topics.py`. A change in Buttondown
  doesn't reach the site until someone copies it.
* The sign-up form sends one `tag` field per ticked box to Buttondown's embed-subscribe endpoint. A small script
  blocks submitting with no box ticked; with JavaScript off, someone can still subscribe with no topic.
* OPM data releases is built on the user's fork, not in Impact-Map's repo; its card also links the Hugging Face
  dataset and the GitHub issues Impact-Map's pipeline opens for each release.
* Editions are the emails as sent. A correction made after sending has to be committed to the pipeline's post file.
* Feeds hold the newest 50 editions per topic and 100 overall.
