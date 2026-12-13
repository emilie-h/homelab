# feed-enhancer

Checks RSS feeds, rewrites each new item with a small local model (Ollama), and publishes it:

- a LAN page on port 8020 (also `/health` and `/eval`),
- optionally a Discord channel through a webhook (title, short summary, image, link).

Per item: the leading `[Source]` tag is kept as is, the title is put in sentence case, a summary of at most two sentences is written, and the first full-size image is kept. If the model fails or returns something unusable, a code-only fallback (caps fix, first sentences) is used, so a post always goes out.

## Configure (private, never committed)

Copy `config.example.yaml` to `<repo>/private/feed-enhancer/config.yaml` and add feeds. The `private/` folder is git-ignored; Ansible copies it to the server with mode 0600. Webhook URLs are credentials (anyone holding one can post to the channel): put them in `secrets/feed-enhancer.enc.yaml` (SOPS, see the `.example`) and reference them from a feed with `discord_webhook_env: DISCORD_WEBHOOK_URL`. They reach the container as environment variables and are never written to disk on the server. If one leaks, delete the webhook in Discord (channel settings > Integrations) and create a new one.

First run of a new feed: existing items are marked as seen and not posted (`backfill: 0`), so a channel is not flooded.

## Switch model or prompt (light MLOps)

1. `docker exec ollama ollama pull <model>`
2. Add a new profile in `profiles.yaml` (and a new prompt file if needed). Never edit a profile in use: each stored output records its profile, model and a hash of both.
3. Compare: `docker exec feed-enhancer python -m app.evaluate --profiles v1,v2 --sample 20`, then open `/eval` for a side-by-side read. The report (latency, fallback rate, caps fixed, summary length) is saved as `eval-<date>.md` in the data folder.
4. Set `profile:` (per feed) or `default_profile:` in the private config and redeploy.

## Test without posting

Set `FEED_DRY_RUN: "1"` in the stack's inventory env: embeds are printed to the container log (`docker logs feed-enhancer`) instead of being sent, and stay queued for a later real run.

## Code

`app/text.py` (pure helpers, tested), `app/pipeline.py` (fetch, rewrite, deliver), `app/llm.py` (profiles, Ollama call with a JSON schema), `app/discord.py`, `app/store.py` (SQLite), `app/evaluate.py`, `app/main.py` (web page and poll loop). Tests in `tests/` run during the image build.
