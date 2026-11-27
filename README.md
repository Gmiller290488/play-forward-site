# playforwardapp.com

The website for Play Forward: a home page, privacy policy and support page in English, German, Spanish, French, Italian and Brazilian Portuguese. It's plain HTML and CSS, served as it is.

## Where the words come from

Don't edit the HTML by hand. The copy lives in the app repo, in `play-forward-ios/docs/store/website-*.md`, and `build.py` turns it into the pages here:

```bash
python3 build.py
```

The build expects the app repo next to this one (`../play-forward-ios`). It reads the copy from **`origin/develop`** in that repo, fetching first. It ignores whichever branch you have checked out, so a feature branch can't put old copy on the site. To build from somewhere else, use `--ref feature/some-branch` for a branch, or `--source PATH` for a folder of unsaved edits. It uses only the Python standard library.

After every build it lists anything still to fill in. Those bits also show highlighted in yellow on the pages, so you can spot them. Before publishing, run:

```bash
python3 build.py --check
```

It fails while anything is left to fill in, or while any copy file is still marked for native-speaker review.

## Filling in the gaps

- **`config.json`** holds the things that are the same in every language:
  - `languages`: which languages are published (`en`, `de`, `es`, `fr`, `it`, `pt-br`). Add one once a native speaker has reviewed its copy and you've deleted the review comment at the top of each of its files. The build removes the folders of languages not listed. Only English is live for now.
  - `name`: shown as the developer and in the © line
  - `support_email`: becomes a mailto link
  - `last_updated`: the privacy policy date, as `YYYY-MM-DD`, formatted for each language
  - `app_store_url`: until it's set, the home pages say "Coming soon to the App Store"
  - `contact_address`: set it to `""` to drop the line if you're not listing an address
- **Everything else in [brackets]** is resolved by editing the Markdown in the app repo. That covers the reply time, how long emails are kept, and the two "check on a device" notes. Edit every language, then build again.

The short interface text (nav links, "Skip to content", screenshot descriptions, "Coming soon") lives in `LABELS` at the top of `build.py`. The non-English lines need the same review as the translated pages.

## Preview locally

```bash
python3 -m http.server 8766
```

Then open http://localhost:8766.

## Hosting (GitHub Pages)

1. Create a GitHub repo for this folder and push it. On a free account, Pages needs a public repo. That's fine: nothing here is private.
2. In the repo, go to **Settings → Pages**. Set the source to **Deploy from a branch**, branch `main`, folder `/ (root)`.
3. The `CNAME` file already says `playforwardapp.com`. In Squarespace, go to **Domains → playforwardapp.com → DNS settings**. Remove any default Squarespace records for `@` and `www`, then add:

   | Type  | Host | Data |
   |-------|------|------|
   | A     | @    | 185.199.108.153 |
   | A     | @    | 185.199.109.153 |
   | A     | @    | 185.199.110.153 |
   | A     | @    | 185.199.111.153 |
   | CNAME | www  | `<your-github-username>.github.io` |

4. Once GitHub shows the DNS check passing (this can take an hour or so), tick **Enforce HTTPS**.
5. Optional but worth doing: verify the domain in your GitHub account settings (**Settings → Pages → Add a domain**), so no one else can point a Pages site at it.

## Pages and addresses

The App Store listings and the app (`AppLinks.privacyPolicy`) link to these addresses, so keep them stable:

| Page | English | Other languages |
|------|---------|-----------------|
| Home | `/` | `/de/`, `/es/`, `/fr/`, `/it/`, `/pt-br/` |
| Privacy | `/privacy/` | `/de/privacy/` … |
| Support | `/support/` | `/de/support/` … |

## Images

- `images/app-icon.png`, `apple-touch-icon.png`, `favicon.png`: resized from `play-forward-ios/design/app-icon/icon-1024.png`
- `images/0*.jpg`: Home, SOS start and Journal, taken on the iPhone 17 Pro Max simulator with the **playforward Screenshots** scheme (`-PFDemoData`), light mode, and a clean status bar (see `play-forward-ios/docs/SCREENSHOTS.md`). Resized to 1100 px tall, JPEG quality 82. Retake them whenever the app's design changes.
