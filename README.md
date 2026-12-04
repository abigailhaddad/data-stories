# data-stories

The site for Federal Data Stories, an email list where subscribers pick topics: [data-stories.abigailhaddad.com](https://data-stories.abigailhaddad.com/).

## Links

- Site, sign-up and every topic: [data-stories.abigailhaddad.com](https://data-stories.abigailhaddad.com/)
- All topics' feed: [data-stories.abigailhaddad.com/feed.xml](https://data-stories.abigailhaddad.com/feed.xml)

## How it works

- Text and topics: [`src/data_stories/site.yaml`](src/data_stories/site.yaml). Every topic's Buttondown tag, description and source, and the site's own sentences. [`scripts/sync_buttondown.py`](scripts/sync_buttondown.py) copies the descriptions to Buttondown.
- Build: [`src/data_stories/build.py`](src/data_stories/build.py) reads each pipeline's `posts/` and `methods/` and writes the site; its docstring has the post format, and any post that breaks it stops the build.
- Deploy: [`.github/workflows/deploy.yml`](.github/workflows/deploy.yml) checks out each pipeline repo listed there and publishes to Cloudflare Pages.
- Drafts to share by link: each [`previews/`](previews/)`<name>.md` (front matter `title`) is built to `/preview/<name>/`, marked noindex and linked from no other page or feed.
- Link and feed checks: [`scripts/check_site.py`](scripts/check_site.py)

## Adding a topic

1. Create the Buttondown tag (subscriber-editable).
2. Add an entry to [`site.yaml`](src/data_stories/site.yaml) with the same tag name and a group (a second email under an existing tag is another entry in that topic's `sources`), then run `scripts/sync_buttondown.py --apply` to set its public description.
3. Have the pipeline commit each sent edition to `posts/<slug>/` and its method to `methods/<slug>.md`, and add the repo's checkout and `--posts`/`--methods` lines to [`deploy.yml`](.github/workflows/deploy.yml).

## Running locally

```bash
uv sync
uv run python -m data_stories.build --posts ../usajobs-weekly/posts --out dist
uv run python scripts/check_site.py dist --external
uv run pytest
```

## License

[MIT](LICENSE)
