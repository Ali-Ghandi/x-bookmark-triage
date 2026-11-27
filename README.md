# x-bookmark-triage

A local web app that fetches your X bookmarks, groups them by topic or author, and lets you open, mark read, or remove them from the keyboard. Read state stays on your machine. Nothing is posted back to this repo.

## Set up an X app

1. Create a project and app at https://developer.x.com/en/portal/dashboard
2. Choose a native or single-page (public) app so it can use OAuth 2.0 PKCE. You do not need a client secret.
3. Set the callback URL to `http://127.0.0.1:8787/callback`
4. Add the scopes `bookmark.read`, `bookmark.write`, `tweet.read`, `users.read`, and `offline.access`
5. Copy `.env.example` to `.env` and paste your Client ID

## Run

```
python3 app.py
```

Open http://127.0.0.1:8787, sign in with X, then use `j`/`k` to move, `o` to open, `r` to mark read, and `x` to remove (press `x` twice to confirm).

`python3 -m unittest discover -s tests` runs the tests.
