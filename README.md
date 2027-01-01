# Blockhaven

The public pages for the **Blockhaven** YouTube channel and the OAuth client
that publishes to it.

Google requires every production OAuth 2.0 client to have a publicly
accessible home page carrying a link to a privacy policy. That is all this
repository is: three static pages, no scripts, no tracking, no build step.

| Page | What it is |
|---|---|
| `index.html` | What the channel is, and what the uploader application does |
| `privacy.html` | Which Google scopes it uses, what it keeps, what it never does |
| `terms.html` | Terms covering the application |

Served by GitHub Pages from the default branch.

The channel's pipeline — stories, renderer, voice, uploader — lives in a
separate private repository. Nothing in this one touches it.
