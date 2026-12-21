# Tandem for Music Assistant

A [Music Assistant](https://music-assistant.io) music source that plays the audiobooks in your
[Tandem](https://github.com/jlafuenti/Book-Sync) library on any speaker Music Assistant can reach,
starts each book where you left off in Tandem, and saves your place back to Tandem while you
listen. Pick the book up later in the Tandem app or the web reader and it opens at the spot the
speaker stopped.

It talks to Tandem only through Tandem's public API, with a per-user API key. Nothing on the
Tandem server has to change.

**Status: beta.** This is a community provider: the Music Assistant project does not review,
test or support it. Questions and bug reports go to
[this repository's issues](https://github.com/jlafuenti/tandem-music-assistant/issues).

## Requirements

- **Music Assistant 2.11 or newer**, the first release with the community catalog.
- **Tandem** new enough to have API keys (Account → Connected apps).
- Music Assistant must be able to reach Tandem's URL for as long as you listen.

## Install

1. In Music Assistant, open **Settings → Marketplace**, enable the **community catalog** and accept
   its note (only an administrator can).
2. Find **Tandem** and install it.

That works the same in the Home Assistant app and in Docker, and the provider stays installed
across Music Assistant updates. New releases of this provider reach your server through the
catalog; you do not copy any files.

## Set up

1. In Tandem, open **Account → Connected apps → Connect an app**, give the key a name such as
   "Music Assistant", confirm your password, and copy the key (`tandem_…`). It is shown once.
2. In Music Assistant, open **Settings → Music sources → Add → Tandem**.
3. Enter the **Tandem URL** (the address you open Tandem at, e.g. `https://tandem.example.com`)
   and the **API key**, and save. The provider checks both against Tandem right away and says on
   the form if the URL does not answer or the key is refused.
4. Check the source's **Access** setting. Music Assistant 2.11 gives every music source an owner,
   and a source without one shows "Nobody can use this source" and an empty library. A source
   restored from a backup, or carried over from an older Music Assistant, starts out that way:
   set yourself as its owner.
5. Music Assistant then imports your audiobooks into its library. The first import fetches each
   book's chapter list, which Tandem reads from the file, so a large library takes a little while
   the first time.

**One instance per person.** A key is one Tandem account, and positions are saved for that
account. For a household, each person makes their own key in Tandem and adds their own Tandem
source in Music Assistant, owned by their own Music Assistant user, so everyone sees their own
books and keeps their own place. With more than one, Music Assistant names them
"Tandem [username]".

## How resume and progress work

- **Starting a book.** Right before playback Music Assistant asks Tandem for the position. For a
  book that is **paired** with an ebook in Tandem, that is the pair's shared position, so it
  includes reading you did in the ebook; for an audiobook on its own, it is the audiobook's
  position. If Tandem has none, Music Assistant uses its own record, which for a book never
  played starts at the beginning. When both exist, Music Assistant takes Tandem's if it was
  saved more recently than its own, and otherwise the further of the two.
- **While you listen.** Music Assistant reports progress every 30 seconds and when you pause,
  stop or skip; each report is saved to Tandem. The first save after you press play also marks
  the audiobook as what you were last doing, so the Tandem apps open that book in the player next
  time; later saves only move the position.
- **Finishing.** When Music Assistant says the book is fully played, Tandem marks it completed.
  A "fully played" report far from the end, which a misbehaving speaker can send, is ignored.
- **Marking unplayed.** "Mark as unplayed" in Music Assistant clears the completed flag in
  Tandem. It does not move or delete the saved position: an API key cannot delete a position,
  so reset it in Tandem if you want to start over.
- **Somebody listened further elsewhere.** If Tandem already holds a newer position (you kept
  reading on your phone), Tandem refuses the older one and the next report saves the live
  position. Nothing is retried in the background.
- **"In progress" in Music Assistant.** After each library sync, and every 5 minutes while the
  provider is loaded, Tandem's positions are copied into Music Assistant's own play history: a
  book you started on your phone or in the ebook (for a paired book) shows in Music Assistant's
  "In progress" row, and a book finished in Tandem shows as played. This only reads from Tandem;
  it never writes a position back or marks a book as what you were last doing. A book is
  updated only when its Tandem position changed, and not when Music Assistant itself played it
  more recently than Tandem's position was saved. Resetting a book's progress in Tandem
  removes it from Music Assistant's history on the next copy, whether the book got there by this
  copy or by playing it through Music Assistant.
- Saved positions show **Music Assistant** as the device.

## Limitations

- Audiobooks only: no podcasts, playlists, artists or search inside the provider (Music
  Assistant's own library search covers the imported books). Authors and narrators are shown as
  text, not as browsable artists.
- Books Tandem holds as a folder of many tracks are not in Tandem's audiobook list, so they do
  not appear here either.
- Chapters are read when a book is first imported and re-read when its file changes; a chapter
  title edited in Tandem shows up after the next library sync.
- The ebook side is not touched: the readers work out their page from the audio position the next
  time they open the book.
- Playback is streamed from Tandem through Music Assistant: the Tandem server must be reachable
  from Music Assistant for as long as you listen.

## Security notes

- The key is sent only in the `Authorization` header. It is never put in a URL, never logged and
  never included in an error message.
- Audio reaches Music Assistant's player pipeline through a small proxy route on Music
  Assistant's own stream server. Each stream URL carries a random token that unlocks one
  audiobook, expires when unused for six hours, and is discarded when the provider unloads; it is
  not your API key and cannot reach anything else in Tandem.
- What the key can reach in Tandem is fixed by the server: reading the audiobook library,
  streaming audio and covers, and reading and saving that user's positions (see "API keys" in Tandem's API docs). It cannot change the account or reach any admin route.
- Revoke the key in Tandem (Account → Connected apps) to cut Music Assistant off at once.

## Troubleshooting

- **"Tandem refused the API key" / the provider shows a login error (HTTP 401).** The key is
  mistyped, expired, or revoked, or the account's password was changed or all devices were signed
  out (both end every key). Make a new key and re-run the provider's setup in Music Assistant.
- **HTTP 403.** The account must set a new password first (sign in to Tandem on the web once), or
  the key was used for something it is not allowed to reach.
- **"Could not reach Tandem".** Check the URL from inside the Music Assistant container, e.g.
  `docker exec <music-assistant-container> python -c "import urllib.request; print(urllib.request.urlopen('https://tandem.example.com/api/health').status)"`.
- **Tandem's books do not show up.** Check the source's **Access** setting (Set up, step 4).
- **Books are listed but do not play.** Look for the Tandem provider's warnings in Music
  Assistant's log. A line like `Tandem GET /api/files/audiobook/12 answered HTTP
  404` means the file is missing on the Tandem server.

## Development

You need [uv](https://docs.astral.sh/uv/) and ffmpeg 8 or newer, or Docker and VS Code with the
Dev Containers extension (the repository has a development container).

```sh
uv sync
uv run pytest        # the tests, including a real Music Assistant server that loads the provider
uv run ruff check .
uv run mypy
scripts/run.sh       # a Music Assistant server in dev mode with this provider, on port 8095
```

`tests/test_provider.py` boots the Music Assistant server pinned in `pyproject.toml` and adds the
provider through its setup form against a fake Tandem (`tests/fake_tandem.py`): setup, library
sync, the playlog import, streaming through the proxy route and writing progress back. The other
tests cover the HTTP client, the mapping of Tandem's JSON, the progress rules, the stream proxy and
the setup flow on their own. CI also runs the community catalog's checks against the nightly and
the 2.11 channel.

The server pin is the `music-assistant` line in `pyproject.toml`; move it with
`uv run python scripts/server_pin.py <version>` and `uv lock`, or the **Server pin** workflow.

## Releasing

Publish a GitHub release (not a pre-release) whose tag is the version, such as `v1.0.1`. The
community catalog picks it up overnight, checks it against each channel and offers it where it
passes.

## Licence

AGPL-3.0, like Tandem. See [LICENSE](LICENSE).
