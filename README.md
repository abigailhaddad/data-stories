# data-stories

The site for Federal Data Stories, an email list where subscribers pick topics: [data-stories.abigailhaddad.com](https://data-stories.abigailhaddad.com/).

## Links

- Site, sign-up and every topic: [data-stories.abigailhaddad.com](https://data-stories.abigailhaddad.com/)
- All topics' feed: [data-stories.abigailhaddad.com/feed.xml](https://data-stories.abigailhaddad.com/feed.xml)

## How it works

- Topics: [`src/data_stories/topics.py`](src/data_stories/topics.py). Each entry names the Buttondown tag, its public description, and either the pipeline repo whose `posts/<slug>/` holds its editions or the topic's own site.
- Build: [`src/data_stories/build.py`](src/data_stories/build.py) reads each pipeline's `posts/` and `methods/` and writes the site; its docstring has the post format, and any post that breaks it stops the build.
- Deploy: [`.github/workflows/deploy.yml`](.github/workflows/deploy.yml) checks out each pipeline repo listed there and publishes to Cloudflare Pages.
- Link and feed checks: [`scripts/check_site.py`](scripts/check_site.py)

## Adding a topic

1. Create the Buttondown tag (subscriber-editable, with a public description).
2. Add an entry to [`topics.py`](src/data_stories/topics.py) with the same tag name and description.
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
