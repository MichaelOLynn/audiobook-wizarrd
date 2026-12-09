<div align="center">

<img src="docs/logo.svg?v=0.10.22" alt="AudioBook Wizarrd logo" width="128">

# AudioBook Wizarrd

**Your audiobook series, complete – and a player that knows what comes next.**
A self-hosted audiobook stack around [Audiobookshelf](https://www.audiobookshelf.org/): it keeps your series complete (the job
Sonarr does for TV shows), checks and files every download, and adds requests, stats and its own listening app.

**Just want your series complete?** Pick **[Essential](#-essential-or-complete)** in the setup wizard: library, missing books,
calendar and downloads – nothing else. Player, discover, stats and more users are one switch away whenever you want them.

[![CI](https://github.com/moritzfrey95-beep/audiobook-wizarrd/actions/workflows/ci.yml/badge.svg)](https://github.com/moritzfrey95-beep/audiobook-wizarrd/actions/workflows/ci.yml)
[![License: GPL-3.0](https://img.shields.io/badge/license-GPL--3.0-blue.svg)](LICENSE)
![Version](https://img.shields.io/badge/version-0.11.9-d23a63)
![Docker](https://img.shields.io/badge/docker-ready-2496ED?logo=docker&logoColor=white)
![Android](https://img.shields.io/badge/Android-app-3DDC84?logo=android&logoColor=white)
![Languages](https://img.shields.io/badge/UI-English%20%7C%20Deutsch%20%7C%20Fran%C3%A7ais-555)
[![Ko-fi](https://img.shields.io/badge/Ko--fi-support-FF5E5B?logo=ko-fi&logoColor=white)](https://ko-fi.com/audiobookwizarrd)

[Essential](#-essential-or-complete) · [Features](#-features) · [Screenshots](#-screenshots) · [Quick start](#-quick-start) · [Android app](#-android-app) · [Configuration](#%EF%B8%8F-configuration) · [How it works](#-how-it-works) · [FAQ](#-faq) · [Deutsch](#-deutsch)

<img src="docs/screenshots/series.png?v=0.10.22" alt="Series overview" width="900">

<img src="docs/screenshots/m-listen.png?v=0.10.22" alt="Listen" width="200"> <img src="docs/screenshots/m-player.png?v=0.10.22" alt="Player" width="200"> <img src="docs/screenshots/m-readalong.png?v=0.10.22" alt="Read along" width="200"> <img src="docs/screenshots/m-slept.png?v=0.10.22" alt="Fell asleep?" width="200">

</div>

---

## 👋 What is this?

You love long audiobook series. Audiobookshelf stores and streams them beautifully – but it does not tell you that volume 7 came
out last week, that the German edition is missing two books, or that a new volume is announced for March.

**AudioBook Wizarrd (ABW)** looks at every series in your library, compares it with everything Audible knows about that series,
and shows you at a glance what is complete, what is missing and what is coming. If you want, it goes one step further: it searches
your own indexers through Prowlarr, downloads with SABnzbd, NZBGet, qBittorrent, Transmission, Deluge, Real-Debrid or TorBox,
**checks every download** (runtime, tags, a spoken intro) and files it neatly into your library – then tells Audiobookshelf to rescan.

Since 0.9 ABW also **plays** your books: a player built around series (the next volume is always one tap away), with sleep timer,
bookmarks, listening history and a *"Fell asleep?"* question in the morning. The **Android app** adds background playback, offline
downloads that manage themselves, notifications and **read-along**: the e-book text highlighted word by word while you listen,
with speech recognition running on your phone.

Everything runs on your own server. ABW talks only to services you run yourself and to the public Audible catalogue.

> **Status:** early (0.x). ABW is used every day on one home server with a library of several thousand audiobooks.
> Expect rough edges, and please [open an issue](../../issues) when you find one.

---

## 🎯 Essential or complete

ABW can do a lot – but you do not have to start with all of it. The setup wizard asks first how much you want:

- **Essential:** your series with every volume, the list of **missing books**, the **release calendar**, notifications and the
  admin area with search, downloads and the arrival check. No player, no extra users, no discover. A lean Sonarr for audiobooks.
- **Complete:** everything – adds the built-in player and Android app, To Read, discover and recommendations, ratings, listening
  history, year in review, statistics and more users.
- **Choose yourself:** turn features on one by one.

You can change this any time under *Settings → Features*. Whatever you turn off disappears from the navigation for everyone and
its background jobs stop; saved data stays, so switching back on picks up where you left off.

<p align="center">
<img src="docs/screenshots/essential-wizard.png?v=0.11.9" alt="Setup wizard: Essential, Complete or choose yourself" width="660">
</p>

| Essential on the desktop | Essential on the phone |
|---|---|
| <img src="docs/screenshots/essential.png?v=0.11.9" alt="Series overview in Essential mode" width="600"> | <img src="docs/screenshots/m-essential.png?v=0.11.9" alt="Series overview in Essential mode on the phone" width="220"> |
| <img src="docs/screenshots/missing.png?v=0.11.9" alt="Missing books with filters" width="600"> | <img src="docs/screenshots/m-missing.png?v=0.11.9" alt="Missing books on the phone" width="220"> |

<p align="center">
<img src="docs/screenshots/features.png?v=0.11.9" alt="Settings: turn features on or off" width="760">
</p>

---

## ✨ Features

The app is organised in five tabs – **Library**, **Discover**, **Listen**, **Listening history** and **Statistics** (in the Android
app: **Downloads**) – plus notifications, and for admins the **Admin** area (the wrench at the top): an overview of what needs you, the automation
tiles, review, tools, users and connections.

### 🎧 Listen – a player built for series

**Overview**
- **Continue listening** with one tap; the tile opens the player at your position without starting playback
- **Next:** the remaining volumes of the series you are listening to, then the next series from your To Read list
- **To Read** per user, one line per series: the next volume, progress across the whole series (volumes and hours) and an
  **estimated finish date** based on your own listening pace. It fills itself – finish a volume and the series moves up with the next one
- Overview and lists come from the device cache first, so they are there instantly, then refresh quietly

**Player**
- Cover-first player that fits every screen, from small phones to tablets; on wide screens chapters, bookmarks and *Next* sit
  in a side panel. A mini-player follows you through the app, and in the browser a **pop-out window** stays on top of other windows
- **Chapter bar** and book progress with *"14 h 5 min left"* and *"ends Mon 12:01"* (speed taken into account)
- **Speed per book** (0.8× to 2×), remembered for each book
- **Skip back / forward** (adjustable) and **rewind after a pause** (5 s after a minute, 15 s after 10 minutes, 30 s after an hour)
- **Undo a jump:** tapped the wrong chapter? *"Back to 10:27:47"* puts you where you were
- **Sleep timer:** minutes, end of chapter, or **smart** (the next chapter end within 20–40 minutes); fades out over the last
  30 seconds, plays a soft warning tone, **shake the phone for 5 more minutes**, and can start **automatically at night**
- **Bookmarks** with an optional note, synced with Audiobookshelf
- **Listening history per book:** every session with time, device, chapter and position – jump to where a session started or ended
- **"Fell asleep?"** – the first time you open the app in the morning after a long evening session, ABW offers to go back to where
  that session started
- **Next book automatically:** when a book ends, the next volume (or the next series from *Next*) starts, and ABW asks you to rate
  the book you just finished
- **Share a moment:** send a clip of 5 seconds to 5 minutes (up to or from your position) to another ABW user as a link, valid
  30 days. It opens on its own page with cover, sender and a big play button, and does not count as listening for the recipient
- **Recommend** a series to another user straight from the player
- **Keyboard shortcuts** on the desktop (space, arrows, `B` for bookmark, `[` `]` for speed)
- Progress is written to **your own Audiobookshelf account** – ABS stays the source of truth, other ABS apps continue where you stopped

**Rate and recommend**
- **Rate what you heard** with 1–5 stars (whole series at once or per volume) – ABW asks right after you finish a book; ratings
  given offline are sent later
- **Recommend to others:** pick a series you've finished and send it to another user – it shows up in their To Read, where they
  decide *top*, *bottom* or *not on my list*. ABW won't let you recommend what the other person already heard or has listed
- **Admins decide who may recommend to whom:** only to admins, everyone to everyone, a custom *from → to* table, or off
- **Mark as listened** in ABW, synced back to Audiobookshelf for every linked account

### 📱 Android app

**Why its own app?** There are excellent Audiobookshelf clients – [Absorb](https://github.com/pounat/absorb) among them, which the author
used for years. The ABW app exists only for what an external client can't do: your **To Read list is the play queue**, ABW **asks for
a rating** whenever you finish a book (so *For you* and recommendations keep getting better), and admins can make **every manual
decision** of the Workshop (pick a result, import anyway, link editions …) right from the phone. Progress goes to your own
Audiobookshelf account, so other clients keep working side by side.

- A small native app around the ABW interface: playback runs in an Android media service, so it continues with the **screen locked**,
  with lock-screen and headset controls, and the sleep timer keeps working in the background
- **Offline listening that manages itself:** a short setup asks for the network (Wi-Fi only or also mobile data) and a storage limit
  (3–10 GB). The app keeps the current book and the **next 3 volumes** of the series on the phone; at the end of a series the
  first volume of the next one. Follow-up volumes are fetched once you are a fifth into the current book, and a book you only
  sampled for a few minutes does not reshuffle the plan
- **Clean-up rules:** finished books are removed right away, other books 4 weeks after you last listened; when the limit is full,
  the book you haven't touched longest makes room. **Pin** a book to keep it. Never removed: the current book and the next one
- **Downloads tab** with storage used, progress per book, pin and delete
- Plays from the downloaded files even if the network drops mid-stream; listening time recorded offline is sent to Audiobookshelf
  as soon as the server is reachable again. The interface itself also starts without network
- **Read along** *(app 2.9 and newer)*: if an EPUB lies next to the audiobook, the app transcribes the audio **on the phone**
  ([whisper.cpp](https://github.com/ggml-org/whisper.cpp), nothing leaves the device), finds the spoken words in the e-book and
  highlights them as you listen – the whole sentence in a light tone, the current word strong, with a soft wave between them.
  Follows the text automatically, *play from here* by tapping a word, font size and four colour pairs for light and dark mode,
  three model sizes (32–190 MB, downloaded once and verified by checksum). The e-book text is kept for offline books too
- **Notifications** as real Android notifications (new volumes, recommendations, …) – no Google services needed, the app picks
  them up from your server
- **Updates itself** from this repository's GitHub releases, after checking checksum, package name and version
- Your server address on first start, nothing else; no account data is stored in the APK

### 📚 Library – every series, complete
- **Every series with all its volumes** from the public Audible catalogue: covers, release dates, runtimes, narrators. The Audible
  store is chosen per library (audible.com, .co.uk, .ca, .com.au, .de, .fr …); above the list you see how many series still wait for
  their check, how far a running check is and when the next one starts
- **Missing books** as one list: every volume you do not have yet, filtered by *Monitored*, *Other language*, *Turned off* or *All*
  and by language, with a search field. Start an automatic or a guided search right from the row
- **Volumes Audible does not carry:** some publishers sell new volumes only in their own shop. ABW checks
  [Audiobook Guild](https://www.audiobookguild.com/), AudioSilo and (with a free API key) [Hardcover](https://hardcover.app/)
  once a week per series and adds those volumes as missing or announced; Hardcover also knows e-books and announces volumes early
- **Status at a glance:** complete, incomplete, new book coming, actively searching, downloading, in review
- **English, German, French and Dutch editions on one card**, plus alternative recordings (full cast, dramatized, other narrators) as their own rows
- **Standalone books** grouped per author, **omnibus editions** recognised and not counted as missing volumes
- **Ignore single volumes** you don't want (a 7.5 novella, a spin-off): they no longer count as missing and are never searched
- **Filters** by language, status, genre, tag and who requested it; **sort** by name, recently added, missing volumes, next release,
  length – tucked behind one floating filter button, only the search stays at the top. The first cards from last time appear instantly
- **Series page:** every volume with your rating, listened state, EPUB, a manual or automatic search button and per-series automation;
  tap a cover to play that volume in the player
- **Authors:** all authors with books in any of your languages, and how many more series Audible has from them; **merge authors**
  Audible lists under several spellings (with suggestions)
- **Ended series:** mark a series as ended by the author – it shows as such and Audible is only checked monthly; a new volume lifts the mark
- **Several libraries per language:** add more Audiobookshelf libraries (split by genre, or a small one for family members), each
  with its own folder. ABW reads all of them, files missing volumes into the library that already holds the series, and users
  linked to an Audiobookshelf account only see the libraries they can see there

### 🧭 Discover – find your next series
- **For you:** suggestions built from what you finished and how you rated it – more volumes heard and more stars count more,
  low ratings push similar titles down. Sub-genres like LitRPG, Cozy or Isekai come from Audible and (optionally) Goodreads
- **From your authors:** series by authors you already listen to that are not in your library yet
- **Top lists:** Audible bestsellers and new releases per language, and a **free search** of the Audible catalogue
- One click on **Add** puts a title or series into the library as *missing* (searched with priority); **Add to To Read** also queues it for you
- **Goodreads:** link your shelf (or import the CSV export) – new books on it are added and searched automatically

### 🔔 Notifications – never miss a release
- **Follow** series and authors with the bell: get notified when a new volume is announced, released, or lands in your library,
  and when an author starts a new series
- **Follow narrators:** a new audiobook read by a narrator you follow is reported, checked daily on audible.com and audible.de
- **Delivered** in the app, as **browser push**, as **Android notifications**, via [ntfy](https://ntfy.sh) or a **webhook**
  (Discord, Slack, Teams, JSON)
- **Choose what you get:** every notification type can be switched off per user (e.g. no e-book messages), series can be **muted**
  without unfollowing, and push can come as a **weekly digest**
- **Release calendar** of upcoming volumes for the series you follow (or all languages), also as a **calendar subscription** (`.ics`)
  for Google, Apple or Outlook calendar, filtered by language and by what you follow
- **Atom feed** of your notifications (new in library, announced, released, narrators) for any feed reader

### 📊 Listening history and statistics
- **Listening history** from Audiobookshelf's sessions: week, month and year recaps per account or for everyone, compared with the
  previous period – listening time, books, days, streaks, most listened, longest session, devices and apps, a weekday × hour heat map,
  and books that were started but left lying
- **Year in review:** your listening year as a deck of cards to swipe through – hours compared with last year, book of the year,
  most listened series, authors, the voice of your year, fastest book, series completed, months, habits, German vs. English;
  per account or for everyone together
- **Statistics:** series, books, runtime, storage, missing and announced volumes, languages compared, longest series, authors and
  narrators by runtime, best authors / narrators / series by stars, star distribution, who requested what, and ABW's own activity
  in the last 24 hours and 7 days
- **My ratings** and a **top list per tag** (your best LitRPG, your best Cozy Fantasy …)

### 🔎 Workshop – search, download, check, import (admins)
- Search via **[Prowlarr](https://prowlarr.com/)** across your Usenet and torrent indexers, with several query variants per volume;
  magnet-only indexers (no download link, just a magnet) work too. Usenet indexers can also be added **directly via Newznab**, without Prowlarr
- Download via **SABnzbd** (or anything with its API) or **NZBGet**, and **qBittorrent**, **Transmission**, **Deluge**, **Real-Debrid** or
  **TorBox**, each into its own folder; finished torrents are stopped, or keep seeding if you switch that on (private trackers)
- **Scoring with reasons:** every result is rated *sure*, *possible* or *rejected* – and ABW tells you why (title, volume number,
  author, narrator, language, size, omnibus, uploaded before release …). Results the same size as a download that already failed the
  runtime check are never *sure*, and a result that has disappeared at the indexer counts as failed, so the next best one is tried
- **Guided search** for manual control, **automatic search** for the boring part (with back-off: 1, 2, 4, 7 days)
- **Arrival check – nothing unchecked reaches your library.** Every download, manual import and quality upgrade goes through it:
  - **Files:** every file is probed, and the first and last 30 seconds are actually decoded, which catches truncated or corrupt
    files. It also flags zero-byte gaps left by unfinished torrents, archive parts that were not fully unpacked, and the same book
    in two formats in one folder (the M4B is kept)
  - **Runtime vs. Audible with a diagnosis** instead of a plain *wrong*: within a few minutes is fine, up to an hour is flagged for a
    look. Beyond that ABW tells an **omnibus** (volume range or collection word in the name, or the runtime matches the whole
    series, then it is split per volume) from **another recording** (dramatized instead of unabridged …), an **abridged or
    incomplete** download and a mislabelled one
  - **Tags:** the right volume number (ignoring *Part 01*, *(1 of 3)* and numbers that belong to the title), no title of a
    *different* volume of the same series, title and author present
  - **Spoken intro** *(optional, faster-whisper)*: the first 75 seconds are transcribed. Is it the right **language**, are title or
    author named? If the tag says volume 4 but the narrator says *"Book Five"* and the runtime matches to the minute, ABW trusts
    the intro: the tag is wrong, not the book
  - **Narrator** from the intro, the tags and the release name against the edition you track
  - **Verdict in plain words:** *passed* is filed automatically, *doubtful* waits under *Review* with every finding listed, and a
    *rejected* download is never filed. Results with the same size as a download that already failed are never trusted again
- **Omnibus downloads are split** into one folder per volume, by volume number, by title or by Audible runtimes; while an omnibus is
  downloading, the volumes it brings are hidden from *Select a result*
- **Import** into the right folder, next to the volumes you already have; Audiobookshelf is told to rescan. Files are copied or
  hard-linked, the download stays untouched
- **Your folder structure**: `Series/Book X - Title`, `Author/Series/Book X - Title`, Libation's `Title [ASIN]` or your own scheme with placeholders, with a live preview
  and the book is matched with Audible by ASIN
- **Re-file your existing library**: Management › Tools lists every book that is not filed by your scheme, old → new, and moves it
  with one click (a rename on the same drive: Audiobookshelf keeps the item with progress, bookmarks and collections, hardlinks stay); every move can be undone
- **Better editions replace worse ones** automatically; old files go to a **trash folder** on the same drive (a library
  on another drive gets its own), nothing is deleted without a button press
- **ASIN matching:** books in Audiobookshelf without an ASIN get one when the match is sure; where another Audible edition fits
  your files better (runtime, narrator, chapters), *Management › Tools* suggests it with the reasons and lets you apply or keep
- **Quality upgrade:** lists books with weak audio (bitrate below a threshold you set) or shorter than on Audible, and searches for a
  better edition – by hand or automatically, three books an hour. A new copy only replaces the old one after the arrival check finds
  it clearly better
- **Manual import:** folders in an inbox or download folder that ABW did not download itself are listed with suggestions which book
  they are; *Import and check* copies the folder and runs it through the same checks as any download, the source stays untouched
- **Minimum free space:** no new download starts below a free-space limit for the download and library folders, you get a notification instead
- Scoring knows **abridged editions** (at most *possible*) and **German releases of English books**, also German omnibus packs
- **Review** page for everything that needs a decision: import anyway, discard, check again, pick a result, link language editions,
  split omnibuses already in your library
- Optional **e-books** (EPUB) via Usenet, EBookBay or Internet Archive, checked (title, author, language) and placed next to the
  audiobook – even before the audiobook is released, if you like (and ready for read-along)
- Library care: optional **MP3 → M4B** conversion with chapters, **chapters from Audible** for single-file books, **splitting
  omnibus files** already in your library at chapter borders, and a nightly **integrity scan** that finds broken files
  (e.g. zero-filled gaps from unfinished torrents) and searches for a replacement
- **Requested by** tags in Audiobookshelf show which user asked for a book
- Optional: **write metadata into the files** – Audiobookshelf embeds title, author, narrator, series, cover and chapters, ABW checks the tags
- **Automation tiles:** every job as a tile in the order a book travels (search → arrival & import → library care → e-books →
  library growth → notifications), with its switch, sub-options as checkboxes, last and next run and a *run now* button. One
  **Pause everything** button stops all automation and keeps every switch as it was. An **admin overview** shows what needs you
  (review, failed jobs, damaged books, low disk space), key numbers, services and the latest downloads

### 🧰 Built for self-hosters
- **One Docker image**, SQLite, no external database; slim by default, with an optional `-whisper` variant
- **Setup wizard** on first start, every connection editable and **testable in the UI**
- **[Essential or complete](#-essential-or-complete):** start lean with library, missing books, calendar and downloads, and switch on
  listening, discover, ratings, listening history, statistics and more users later under *Settings → Features* (data is kept when
  you turn something off)
- **Multiple users and roles:** create accounts, or **sign in with your Audiobookshelf account** and import its users. The player
  always plays as the signed-in user's own Audiobookshelf account; the app never sees an Audiobookshelf token
- **API keys** per user (`X-Api-Key` header) for your own scripts and tools
- **MCP server** (`/api/mcp`) for AI assistants such as Claude: ask "what is missing in series X?" or "what comes out soon?". Tool descriptions are in English; add `?lang=de` or `?lang=fr` for German or French.
  Read-only unless an admin allows adding requests; a separate switch lets an assistant **pick search results** for admins
  (only from the stored result list, with a daily limit and a note on every download it started, plus the history of earlier picks to learn from)
- **Metrics** for Prometheus (`/api/metrics`) and Home Assistant (`/api/metrics.json`): missing volumes, downloads, next release, listening time
- **Invitation page** for new members: install the app, sign in, request books – with QR codes, valid for 30 days
- **Settings** grouped by topic – account, notifications with your push devices, listening & player, app & offline,
  discover, appearance & language, Goodreads & API keys – with a sidebar on the desktop and a list with sub-pages on the phone
- **English, German and French** interface (per user, follows your browser), your choice of **date and time format**
  (DD/MM/YYYY, MM/DD/YYYY, YYYY-MM-DD, 12 or 24 h), light and dark design, installable as a **PWA** or as the Android app
- **Extensions:** add your own sources as plugins without forking ([details](#-extensions))
- Automation is **off by default** – nothing is downloaded or moved until you switch it on

---

## 📸 Screenshots

All screenshots use a demo library with made-up users and listening sessions. The read-along text is from
*Alice's Adventures in Wonderland* (public domain).

### Listening on the phone (Android app)

| Listen | Player | Next | Sleep timer |
|---|---|---|---|
| <img src="docs/screenshots/m-listen.png?v=0.10.22" alt="Listen overview" width="200"> | <img src="docs/screenshots/m-player.png?v=0.10.22" alt="Player" width="200"> | <img src="docs/screenshots/m-next.png?v=0.10.22" alt="Next volumes" width="200"> | <img src="docs/screenshots/m-sleep.png?v=0.10.22" alt="Sleep timer" width="200"> |
| **History of a book** | **"Fell asleep?"** | **Read along** | **More** |
| <img src="docs/screenshots/m-history.png?v=0.10.22" alt="Listening sessions of a book" width="200"> | <img src="docs/screenshots/m-slept.png?v=0.10.22" alt="Fell asleep?" width="200"> | <img src="docs/screenshots/m-readalong.png?v=0.10.22" alt="Read along" width="200"> | <img src="docs/screenshots/m-more.png?v=0.10.22" alt="More actions" width="200"> |
| **Offline downloads** | **A shared moment** | | |
| <img src="docs/screenshots/m-downloads.png?v=0.10.22" alt="Downloads" width="200"> | <img src="docs/screenshots/m-share.png?v=0.10.22" alt="Shared moment" width="200"> | | |

### On the desktop

| Player with chapters, bookmarks and *Next* | Listen |
|---|---|
| <img src="docs/screenshots/player.png?v=0.10.22" alt="Player on the desktop" width="440"> | <img src="docs/screenshots/listen.png?v=0.10.22" alt="Listen overview" width="440"> |
| **Series detail** | **Recommend to other users** |
| <img src="docs/screenshots/detail.png?v=0.10.22" alt="Series detail" width="440"> | <img src="docs/screenshots/recommend.png?v=0.10.22" alt="Recommend" width="440"> |
| **Who may recommend to whom (admin)** | **Discover: for you** |
| <img src="docs/screenshots/rec-rules.png?v=0.10.22" alt="Recommendation rules" width="440"> | <img src="docs/screenshots/foryou.png?v=0.10.22" alt="For you" width="440"> |
| **Discover: top lists** | **Rate what you heard** |
| <img src="docs/screenshots/toplists.png?v=0.10.22" alt="Top lists" width="440"> | <img src="docs/screenshots/rate.png?v=0.10.22" alt="Rate" width="440"> |
| **Top list per tag** | **Authors, with merge suggestions** |
| <img src="docs/screenshots/tagtop.png?v=0.10.22" alt="Top list per tag" width="440"> | <img src="docs/screenshots/authors.png?v=0.10.22" alt="Authors" width="440"> |
| **Notifications** | **Choose which notifications you get** |
| <img src="docs/screenshots/notifications.png?v=0.10.22" alt="Notifications" width="440"> | <img src="docs/screenshots/notify-settings.png?v=0.10.22" alt="Notification settings" width="440"> |
| **Release calendar and calendar subscription** | **Listening history** |
| <img src="docs/screenshots/calendar.png?v=0.10.22" alt="Calendar" width="440"> | <img src="docs/screenshots/listening.png?v=0.10.22" alt="Listening history" width="440"> |
| **Statistics** | **My ratings** |
| <img src="docs/screenshots/stats.png?v=0.10.22" alt="Statistics" width="440"> | <img src="docs/screenshots/myratings.png?v=0.10.22" alt="My ratings" width="440"> |
| **Year in review** | **Review: what needs your decision** |
| <img src="docs/screenshots/wrapped.png?v=0.10.22" alt="Year in review" width="440"> | <img src="docs/screenshots/review.png?v=0.10.22" alt="Review" width="440"> |
| **Automation tiles** | **Quality upgrade: books with weak audio** |
| <img src="docs/screenshots/tasks.png?v=0.10.22" alt="Automation tiles" width="440"> | <img src="docs/screenshots/upgrade.png?v=0.10.22" alt="Quality upgrade" width="440"> |
| **Manual import of folders ABW did not download** | **Connections (admin)** |
| <img src="docs/screenshots/manual-import.png?v=0.10.22" alt="Manual import" width="440"> | <img src="docs/screenshots/connections.png?v=0.10.22" alt="Connections" width="440"> |
| **Admin overview: what needs you** | **Setup wizard** |
| <img src="docs/screenshots/admin.png?v=0.10.22" alt="Admin overview" width="440"> | <img src="docs/screenshots/wizard.png?v=0.10.22" alt="Setup wizard" width="440"> |

### More on the phone

| Library | Series detail | For you | Rate |
|---|---|---|---|
| <img src="docs/screenshots/m-series.png?v=0.10.22" alt="Library on the phone" width="200"> | <img src="docs/screenshots/m-detail.png?v=0.10.22" alt="Series detail on the phone" width="200"> | <img src="docs/screenshots/m-foryou.png?v=0.10.22" alt="For you on the phone" width="200"> | <img src="docs/screenshots/m-rate.png?v=0.10.22" alt="Rate on the phone" width="200"> |
| **Notifications** | **Listening history** | **Statistics** | **Year in review** |
| <img src="docs/screenshots/m-notifications.png?v=0.10.22" alt="Notifications on the phone" width="200"> | <img src="docs/screenshots/m-listening.png?v=0.10.22" alt="Listening history on the phone" width="200"> | <img src="docs/screenshots/m-stats.png?v=0.10.22" alt="Statistics on the phone" width="200"> | <img src="docs/screenshots/m-wrapped.png?v=0.10.22" alt="Year in review on the phone" width="200"> |
| **Invitation for new members** | **App guide with one-tap sign-in** | **Settings** | **Automation tiles (admin)** |
| <img src="docs/screenshots/m-invite.png?v=0.10.22" alt="Invitation page on the phone" width="200"> | <img src="docs/screenshots/m-app-guide.png?v=0.10.22" alt="App guide on the phone" width="200"> | <img src="docs/screenshots/m-settings.png?v=0.10.22" alt="Settings on the phone" width="200"> | <img src="docs/screenshots/m-tasks.png?v=0.10.22" alt="Automation tiles on the phone" width="200"> |

### Dark design

<p align="center"><img src="docs/screenshots/dark-detail.png?v=0.10.22" alt="Series detail in the dark design" width="880"></p>

---

## 🚀 Quick start

**You need:** Docker and a running Audiobookshelf with at least one *book* library, plus an API key from Audiobookshelf
(*Settings → API Keys*). Prowlarr and download clients are optional: without them ABW still shows missing and announced
volumes, new books from your authors, the release calendar and notifications.

### Option 1: prebuilt image (easiest)

```sh
docker run -d --name audiobook-wizarrd --restart unless-stopped \
  -p 8790:8790 -e PUID=1000 -e PGID=1000 -e TZ=Europe/Berlin \
  -v "$PWD/abw-data:/data" \
  ghcr.io/moritzfrey95-beep/audiobook-wizarrd:latest
```

Or with Compose:

```yaml
services:
  abw:
    image: ghcr.io/moritzfrey95-beep/audiobook-wizarrd:latest  # :latest-whisper adds the spoken-intro check
    container_name: audiobook-wizarrd
    restart: unless-stopped
    ports: ["8790:8790"]
    environment:
      PUID: 1000          # user that owns your library and download folders
      PGID: 1000
      TZ: Europe/Berlin
    volumes:
      - ./data:/data
      # Only needed when ABW should file books into your library:
      # - /path/to/media:/library-root
```

That is enough to try it. Your library folders are only needed for importing; mount them later and enter them in the
wizard or under *Settings → Connections* as ABW sees them (e.g. `/library-root/audiobooks-en`).

### Unraid

There is a template in [`unraid/`](unraid/audiobook-wizarrd.xml). In the Unraid terminal:

```sh
wget -O /boot/config/plugins/dockerMan/templates-user/my-AudioBook-Wizarrd.xml \
  https://raw.githubusercontent.com/moritzfrey95-beep/audiobook-wizarrd/main/unraid/audiobook-wizarrd.xml
```

Then *Docker → Add Container*, pick **AudioBook-Wizarrd** under *Template* and click *Apply*. App data goes to
`/mnt/user/appdata/audiobook-wizarrd`, ABW runs as `nobody:users` (99:100) like your other containers. The library share is
optional and only needed for importing.

### Option 2: build from source

```sh
git clone https://github.com/moritzfrey95-beep/audiobook-wizarrd.git
cd audiobook-wizarrd
cp .env.example .env
nano .env                      # at least MUSIC_ROOT_HOST and the folder names
mkdir -p data                  # owned by you (ABW_UID, default 1000), not by Docker
docker compose up -d --build
```

### Setup wizard

Open **`http://<your-server>:8790`** and follow the setup wizard:

1. **Scope** – *Essential* (library, missing books, calendar, downloads), *Complete*, or pick features one by one
2. **Account** – create an admin (or skip: then ABW is only reachable from your home network; headless setup below)
3. **Audiobookshelf** – address and API key: test and save *(required)*
4. **Libraries** – pick your English, German, French and/or Dutch library from the list (no IDs to look up), plus their folders
   as ABW sees them (default `/library-root/audiobooks-en`, `-de`, `-fr` and `-nl`, only asked for languages you picked)
   *(required)*. More libraries of the same languages can be added here too, each with its own folder and, if you
   like, its own trash folder (by default a library on another drive gets `.abw-trash` inside it)
5. **Folder structure** – how new books are filed (see below)
6. **Prowlarr** – test the connection, tick the indexers ABW may use
7. **SABnzbd / qBittorrent** – download clients and their finished-download folders
8. **Notifications** and **extras** – all optional

Every step after the libraries can be skipped. After the wizard ABW reads your library and asks Audible about every series.
The first run takes a few minutes for a large library. **All automation stays off** until you enable it under
*Admin → Automation*.

**Headless server, only reachable through a reverse proxy?** Until an admin exists, ABW refuses every request that comes
through a proxy, so nobody else can claim it. Create the admin without a browser instead, then sign in through your proxy:

```sh
docker exec -it audiobook-wizarrd abw-admin create admin    # asks for the password (at least 10 characters)
```

Or set `ABW_ADMIN_USER` and `ABW_ADMIN_PASSWORD` (or `ABW_ADMIN_PASSWORD_FILE` for a Docker secret) for the first start.
They only take effect while there is no account and never overwrite one, so remove them afterwards. Locked out later?
`abw-admin password <name>` sets a new password, `abw-admin list` shows the accounts. An SSH tunnel works too:
`ssh -L 8790:localhost:8790 your-server`, then open `http://localhost:8790`.

> 💡 **Folders are always entered as ABW sees them inside the container.** Mount your library and download folders first;
> the wizard checks that each folder exists and is writable.

### Speech recognition (optional)

The intro check uses [faster-whisper](https://github.com/SYSTRAN/faster-whisper) and makes the image considerably larger, so it is
off by default. Use the image tag `:latest-whisper`, or set `ABW_WHISPER=1` in `.env` and rebuild. Without it, the check simply skips the spoken intro.

---

## 📱 Android app

1. Download `AudioBook-Wizarrd-<version>.apk` from the [releases](../../releases) (tags `app-v…`) and install it
   (Android 8 or newer; allow installing from your browser once).
2. Enter the address of your ABW server on first start and sign in.
3. Answer the two offline questions (network, storage limit) – or skip them and listen by streaming only.

**Setting it up for someone else?** Send them `https://<your-abw>/app`: a phone-friendly guide with the download, the Android
install prompt and a **one-tap sign-in** button. When they are signed in in the browser, the button opens the app with server and
account already filled in (a one-time code, valid for 10 minutes; the app asks for confirmation first). Needs app 2.12 or newer.

From then on the app updates itself from the releases (*Settings → App*). The interface comes from your server, so most new features
arrive with a server update, without a new APK. For listening away from home, ABW needs to be reachable over **HTTPS**; plain HTTP is
only accepted for private network addresses. The app source lives in [`android/`](android/) if you prefer to build and sign it yourself.

Playback needs a direct-play format (MP3, M4B/M4A, AAC, OGG, FLAC); there is no transcoding. iPhone users can use the player in the
browser or keep their favourite Audiobookshelf app – progress is shared through Audiobookshelf either way.

---

## ⚙️ Configuration

There are two layers:

1. **`.env`** – everything Docker needs to know: folders to mount, user/group, ports, image variant.
2. **Settings → Connections** in the UI – URLs, API keys, libraries, indexers. Values saved here are stored in the database
   and **take precedence** over `.env`, so you can configure everything in the browser.

### Folders

| Variable | Mounted at | What it is |
|---|---|---|
| `ABW_DATA` | `/data` | Database, keys, caches. **Back this up.** |
| `MUSIC_ROOT_HOST` | `/library-root` | Folder containing your library folders (`LIBRARY_EN_DIR`, `LIBRARY_DE_DIR`, `LIBRARY_FR_DIR`, `LIBRARY_NL_DIR`) and the trash |
| `USENET_COMPLETE_HOST` | `/usenet-complete` | SABnzbd's finished folder for ABW's category |
| `TORRENT_COMPLETE_HOST` | `/torrent-complete` | qBittorrent's save folder for ABW (`QBIT_SAVE_ROOT` is the same folder as qBittorrent sees it) |
| `WHISPER_MODELS_HOST` | `/models/whisper` | Optional cache for the speech model |
| `ABW_PLUGINS_HOST` | `/plugins` | Optional extensions |

**Seeding and hard links** (private trackers): under *Settings → Connections*, *Keep seeding finished torrents* leaves
finished torrents running; ABW then leaves the torrent and its folder to your download client (or a tool like Cleanuparr) and only
tidies the folder up once the torrent is gone. *Use hard links instead of copies* files a book without taking extra space. Hard
links only work within one file system **and one mount**: mount a common parent folder (e.g. `/mnt/user/data:/media`) and point
the library folders and the torrent folder (`LIBRARY_EN_ROOT`, `LIBRARY_DE_ROOT`, `LIBRARY_FR_ROOT`, `LIBRARY_NL_ROOT`, `TORRENT_COMPLETE_ROOT`) at folders inside it,
as with Sonarr. With separate mounts ABW copies instead. Both are also available as `ABW_TORRENT_SEED=1` and `ABW_IMPORT_HARDLINK=1`.

ABW runs as `ABW_UID:ABW_GID` (Compose, default `1000:1000`) or as `PUID:PGID` (prebuilt image, e.g. `99:100` on Unraid) – make sure that user may read the download folders and write to the library. With `PUID`, ABW takes ownership of `/data` on start; other folders are never changed.

### Services

| Service | Required | Used for | Configure |
|---|---|---|---|
| **Audiobookshelf** | ✅ | library, users, progress, import target | wizard / `ABS_*` |
| **Prowlarr** | for searching | Usenet and torrent indexers | wizard / `PROWLARR_*`, `*_INDEXER_IDS` |
| **Newznab indexers** | optional | Usenet indexers without Prowlarr (URL, API key, categories) | wizard / `ABW_NEWZNAB_INDEXERS` (JSON list) |
| **SABnzbd** or **NZBGet** | optional | Usenet downloads | wizard / `SABNZBD_*`, `ABW_USENET_CLIENT`, `NZBGET_*` |
| **qBittorrent**, **Transmission**, **Deluge**, **Real-Debrid** or **TorBox** | optional | torrent downloads | wizard / `QBIT_*`, `ABW_TORRENT_CLIENT`, `DEBRID_API_KEY` |
| **ntfy** / **webhook** | optional | notifications (browser push works without) | wizard / `NTFY_*`, `ABW_WEBHOOK_URL` |
| **FlareSolverr** | optional | Goodreads genres, some extensions | wizard / `FLARESOLVERR_URL` |

**Audible store:** ABW checks the English library against audible.com and the German one against audible.de. If
Audiobookshelf matches your library against another store (e.g. audible.co.uk), pick the same store per library under
*Settings → Connections → Libraries* or set `AUDIBLE_REGION_EN=uk` (us, uk, ca, au, de, fr, it, es, in, jp). ASINs differ
between stores, so after a change ABW matches the series of that library again.

Secrets can be passed as files (`*_HOST_FILE` in `.env`, mounted read-only) or entered in the UI.
They are never sent back to the browser.

### Running next to other containers

If Prowlarr, SABnzbd & co. live in other Compose projects, add their networks in a `compose.override.yaml` next to
`compose.yaml` (it is ignored by git and loaded automatically):

```yaml
services:
  abw:
    networks: [default, media]
networks:
  media:
    name: my-media-network
    external: true
```

### Indexers from Jackett

Torrent indexers go through Prowlarr (Usenet indexers can also be added directly as Newznab). If an indexer you use is available in [Jackett](https://github.com/Jackett/Jackett) but not
in Prowlarr, add it to Prowlarr as a Torznab feed:

1. Run Jackett in the same Docker network as Prowlarr, add the indexer there and check that its test passes.
2. In Prowlarr: *Indexers → Add Indexer → Generic Torznab*
   - **URL:** `http://jackett:9117` (the container name, not `localhost`)
   - **API Path:** `/api/v2.0/indexers/<indexer-id>/results/torznab/api` (Jackett shows it under *Copy Torznab Feed*)
   - **API Key:** from the top right of the Jackett page
   - **Categories:** Audio/Audiobook (3030), plus Books/EBook (7020) for e-books
3. In ABW: *Settings → Connections → Prowlarr*, test the connection and tick the new indexer for audiobooks or e-books.

If a search shows `HTTPStatusError` for that source, look at Jackett's log first. Sites change their address from time
to time; then set another *Site Link* in the indexer's settings in Jackett. After repeated errors Prowlarr pauses the
indexer ("all selected indexers being unavailable"); running its test in Prowlarr once lifts the pause.

---

## 🧭 How it works

```mermaid
flowchart LR
    ABS[(Audiobookshelf)] -->|library & progress| ABW
    AUD[Audible catalogue] -->|all volumes & dates| ABW
    ABW{{AudioBook Wizarrd}} -->|search| PR[Prowlarr]
    PR --> IDX[(your indexers)]
    ABW -->|download| DL[SABnzbd / qBittorrent]
    DL -->|finished files| CHK[Arrival check]
    CHK -->|passed| LIB[(Library folder)]
    CHK -->|needs a look| REV[Review]
    LIB -->|rescan| ABS
```

1. **Sync** – ABW reads your libraries from Audiobookshelf and asks Audible for every series (respecting a polite request rate).
2. **Gap detection** – volumes Audible knows but your library lacks become *missing*; future ones become *upcoming*.
3. **Search** – for missing volumes ABW queries Prowlarr with several query variants and scores each result
   (title, volume number, author, narrator, language, size, omnibus detection).
4. **Download** – sure results start automatically (if enabled), unsure ones wait under *Review → Select a result*.
5. **Arrival check** – runtime, tags, file integrity and optionally the spoken intro are compared with Audible.
6. **Import** – passed downloads are moved into the library, Audiobookshelf is told to rescan, and the download folder is cleaned up.

Every automatic step can be switched on and off individually, and each series can opt out.

---

## 🧩 Extensions

Usenet and torrent search go through Prowlarr (Usenet also through Newznab indexers added directly). If you have a source Prowlarr cannot handle, write a small plugin instead of
forking ABW. Put a Python module in the folder mounted at `/plugins`:

```python
# /plugins/my_source.py
from pathlib import Path

class MySource:
    key, name, order = "mysource", "My source", 5
    root = Path("/my-downloads")          # finished downloads as ABW sees them

    def configured(self): return True
    def search(self, queries):            # -> (results, errors)
        return [{"guid": "…", "source": self.key, "title": "Author - Title", "size": 300_000_000}], []
    def refresh(self, guid): ...
    def submit(self, guid, marker): ...    # start download into root/marker, return client id
    def status(self, rows): ...            # {download_id: {"state": "downloading", "progress": 0.4}}
    def can_start(self): return True

def register(abw):
    abw.add_source(MySource())
```

By default ABW asks Usenet first, then AudioBookBay, then extensions by their `order`. You can change that under
**Settings › Connections › Source order**. The source higher up also wins when several safe hits are found.

The full interface is documented in [`backend/abw/plugins.py`](backend/abw/plugins.py). Extra Python packages can be installed
at build time with `ABW_EXTRA_PIP`.

---

## ❓ FAQ

<details>
<summary><b>Does ABW change my existing audiobooks?</b></summary>

Only if you switch on import (`ABW_IMPORT_ENABLED=1`) and the related tasks. Replaced files go to a trash folder on the same
disk; nothing is deleted without you pressing a button. Without import, ABW is read-only towards your library.
</details>

<details>
<summary><b>Can I use my own folder structure, e.g. <code>Author/Series/Book 1 - Title</code>?</b></summary>

Yes, in the wizard or under *Settings → Connections → Folder structure*. Pick a template or write your own scheme with
`{author}`, `{series}`, `{seq}`, `{title}`, `{narrator}`, `{year}` and `{asin}`; `/` separates folders. Text in `< >` is dropped when a
value inside is missing, so `{author}/{series}/<Book {seq} - >{title}` files a book without a number simply as its title.
Write `{seq:00}` to pad the number with zeros: `<{seq:00} - >{title}` gives `01 - Title`.
A folder per volume works too: `{author}/{series}/<Book {seq}/>{title}`. If a series already has volumes in your library,
new ones go next to them, whatever the scheme says. ABW never moves existing folders.
Coming from **Libation**? The template *Like Libation* files books as `Title [ASIN]`, the same as Libation's default, and
manual import recognises the `[ASIN]` in folder names.
</details>

<details>
<summary><b>Which languages and Audible regions are supported?</b></summary>

English (audible.com), German (audible.de), French (audible.fr) and Dutch libraries – one Audiobookshelf library per language, each optional.
Audible has no Dutch store; Dutch audiobooks are in the audible.de catalogue (the default) and partly in audible.com's, so pick the store
your Audiobookshelf match uses. French and Dutch editions are paired with their English originals the same way German ones are.
The interface is available in English, German and French. Every audiobook language is one entry in `backend/abw/langs.py`;
open an issue if you need another one.
</details>

<details>
<summary><b>Do I need Usenet or torrents?</b></summary>

No. Without Prowlarr ABW is a very good overview of your series: what is complete, what is missing, what is coming.
</details>

<details>
<summary><b>Can my family use it?</b></summary>

Yes. Create users in *Settings*, or import them from Audiobookshelf so they sign in with their existing password.
Users can listen, browse, rate, keep a To Read list, request books, share moments and recommend series to each other; reviewing
and tasks stay with admins. Under *Settings → Recommend* an admin decides who may recommend to whom. *Settings → Invite* creates an
invitation page with QR codes.
</details>

<details>
<summary><b>Do I have to use the ABW player?</b></summary>

No. ABW reads and writes progress through Audiobookshelf, so you can keep using any Audiobookshelf app and switch between them.
The ABW player was built only for tighter integration: the To Read list is the play queue, finished books are rated right away
(which improves recommendations), and admins can review downloads in the same app.
</details>

<details>
<summary><b>Does read-along send my audio anywhere?</b></summary>

No. Speech recognition runs on the phone with whisper.cpp. The model is downloaded once from Hugging Face and checked against a
fixed checksum; the e-book text comes from your server. Read-along needs an arm64 phone and an EPUB next to the audiobook.
</details>

<details>
<summary><b>Can I expose ABW to the internet?</b></summary>

Only behind a reverse proxy with HTTPS and with sign-in enabled. Without an account ABW refuses requests from outside your network.
</details>

<details>
<summary><b>Where are my settings stored? How do I back up?</b></summary>

Everything lives in `ABW_DATA` (SQLite database `abw.db` plus keys). Back up that folder; `scripts/nightly_backup.py`
shows one way to do it (consistent SQLite backup with rotation).
</details>

---

## 🛠️ Development

```sh
# backend
cd backend
python -m venv .venv && .venv/bin/pip install -r requirements.txt -r requirements-dev.txt
.venv/bin/python -m pytest -q
ABW_DATA_DIR=./data .venv/bin/python -m uvicorn abw.api:app --port 8790

# frontend (proxy to :8790)
cd frontend && npm ci && npm run dev
```

Stack: **FastAPI** + **SQLite** (backend), **React 19**, **Vite**, **Tailwind 4**, **TypeScript** (frontend), one Docker image with ffmpeg.

**Translations:** the code is written in German; English lives in `frontend/src/locales/en.json` and
`backend/abw/locales/en.json`. See [`scripts/i18n/README.md`](scripts/i18n/README.md) for how to add or update translations.

**Contributing:** issues and pull requests are welcome. Please keep pull requests focused, add tests for behaviour changes,
and run `pytest`, `npm run build` and `npm run lint` before pushing – CI does the same.

---

## ☕ Support

ABW is free and stays free – there are no paid features, no premium tier and no perks. If it saves you time and you want to
say thanks, you can support the project on [Ko-fi](https://ko-fi.com/audiobookwizarrd), once or monthly. A star on GitHub,
a bug report or telling a friend helps just as much.

## ⚖️ Legal

AudioBook Wizarrd does not host, index or distribute any content. It is a management tool that talks to software you run
yourself. You are responsible for complying with the laws of your country and the terms of the services you use.
Only download audiobooks you are entitled to. ABW is not affiliated with Audible, Amazon or Audiobookshelf.

## 📄 License

[GPL-3.0](LICENSE) – free to use, change and share, as long as derived works stay open too.

---

## 🇩🇪 Deutsch

**AudioBook Wizarrd** ist ein Hörbuch-Paket rund um [Audiobookshelf](https://www.audiobookshelf.org/): Es hält Serien vollständig
(wie Sonarr bei TV-Serien) und bringt Anfragen, Statistik und einen eigenen Player mit Android-App mit. Es zeigt jede Hörbuch-Serie mit allen Bänden laut Audible, erkennt fehlende und angekündigte
Bände, sucht sie auf Wunsch über Prowlarr, lädt mit SABnzbd oder qBittorrent, **prüft jeden Download** gründlich (jede Datei
angespielt, Null-Lücken, Laufzeit gegen Audible mit Befund wie Sammelband oder andere Aufnahme, Bandnummer in den Tags, Sprache,
Titel und Bandnummer in der gesprochenen Ansage, Sprecher) und legt ihn erst dann sauber in die Bibliothek.

**Essential oder vollständig:** Der Setup-Wizard fragt zuerst, wie viel du willst. **Essential** bringt nur Bibliothek, Liste der
fehlenden Bände, Erscheinungskalender, Meldungen und die Verwaltung mit Suche, Download und Ankunftsprüfung, also ein schlankes
Sonarr für Hörbücher, ohne Player, weitere Benutzer und Entdecken. **Vollständig** schaltet alles ein, oder du wählst die Funktionen
einzeln. Ändern lässt sich das jederzeit unter *Einstellungen → Funktionen*. Was du abschaltest, verschwindet für alle aus der
Navigation, die gespeicherten Daten bleiben. Bilder dazu oben unter [Essential or complete](#-essential-or-complete).

**Das kann ABW**
- **Hören:** Weiterhören mit einem Tipp, «Als Nächstes» mit den weiteren Bänden der Serie und danach der nächsten Serie, To-Read-Liste
  je Benutzer mit voraussichtlichem Ende nach deinem Hörtempo. Player mit Kapitelleiste, Tempo je Buch, Zurückspulen nach einer
  Pause, Sprung rückgängig, Lesezeichen, **Schlaf-Timer** (Minuten, Kapitelende, klug, Ausblenden, Hinweiston, Schütteln für
  5 Minuten mehr, nachts automatisch), **Verlauf je Buch** mit Sprung an Anfang oder Ende einer Sitzung, morgens die Frage
  **«Eingeschlafen?»**, nach dem Buchende der nächste Band und die Bitte um eine Bewertung, **Stelle teilen** als eigene Seite,
  Weiterempfehlen, kleines Fenster im Browser, Tastenkürzel. Der Fortschritt geht an dein eigenes Audiobookshelf-Konto
- **Android-App:** gebaut nur für die engere Einbindung (Absorb ist ein sehr guter Client): To Read ist die Wiedergabeliste, nach jedem Buch kommt die Bitte um eine Bewertung (bessere Empfehlungen), und Administratoren treffen alle Entscheide der Werkstatt direkt in der App. Dazu Wiedergabe bei gesperrtem Bildschirm, **Offline-Hören**, das sich selbst verwaltet (aktuelles Buch und die nächsten
  3 Bände, Speicherrahmen 3–10 GB, nur WLAN oder auch mobil, Löschregeln, Anheften), Tab «Downloads», **Mitlesen** im E-Book
  Wort für Wort mit Spracherkennung im Gerät (whisper.cpp, nichts verlässt das Handy), Benachrichtigungen, Updates aus den
  GitHub-Releases
- **Bibliothek:** jede Serie mit allen Bänden laut Audible (Audible-Store je Bibliothek wählbar), deutsche, englische,
  französische und niederländische Fassung auf einer Karte, andere Sprecher und Hörspiele, Einzelbücher je Autor, Filter nach Sprache, Status, Genre,
  Tag und Wunsch, Autorenübersicht, Autoren zusammenführen, Serien als «vom Autor beendet» markieren, **mehrere Bibliotheken je
  Sprache** (Sicht je Benutzer wie in Audiobookshelf)
- **Fehlend:** alle fehlenden Bände in einer Liste, gefiltert nach überwacht, andere Sprache, abgeschaltet oder alle und nach
  Sprache, Suche direkt aus der Zeile. Einzelne Bände (etwa ein Zwischenband 7.5) lassen sich ignorieren. Bände, die Audible nicht führt, findet ABW bei Audiobook Guild, AudioSilo und (mit
  Schlüssel) Hardcover
- **Entdecken:** Vorschläge «Für dich» aus Gehörtem und Bewertungen, Serien deiner Autoren, Audible-Toplisten und freie Suche,
  Goodreads-Regal als Wunschliste
- **Meldungen:** Serien, Autoren und Sprecher markieren, Meldungen in der App, als Browser-Push, in der Android-App, über ntfy oder
  einen Webhook (Discord, Slack, Teams), jede Meldungsart einzeln abschaltbar, Serien stummschalten, Wochen-Zusammenfassung,
  Erscheinungskalender auch als Kalender-Abo (`.ics`), Atom-Feed
- **Hörverlauf und Statistik:** Hörverlauf je Woche, Monat und Jahr (Konten, Geräte, Uhrzeiten, liegengebliebene Bücher),
  **Jahresrückblick** als Kartenfolge, Statistik zum Bestand, eigene Bewertungen und Topliste je Tag
- **Verwaltung** (Admins): Übersicht mit allem, was dich braucht, die **Automatik als Kacheln** in der Reihenfolge, die ein Buch
  durchläuft (Schalter, Häkchen, «Jetzt starten», **Alles pausieren**), Werkzeuge, Benutzer, Verbindungen und Verlauf
- **Einstellungen** nach Themen: Konto, Benachrichtigungen samt Push-Geräten, Hören & Player, App & Offline, Entdecken,
  Darstellung & Sprache, Goodreads & API-Schlüssel. Zum Verschicken gibt es die **App-Anleitung** `/app` mit Anmeldung per Tipp
- **Suche und Download:** Suche über Prowlarr oder direkt eingetragene Newznab-Indexer (Usenet), Download über SABnzbd oder NZBGet und qBittorrent, Transmission, Deluge, Real-Debrid oder TorBox,
  Bewertung jedes Treffers mit Begründung, **Ankunftsprüfung** vor jeder Ablage (jede Datei angespielt, Null-Lücken, Laufzeit
  gegen Audible mit Befund: Sammelband, andere Aufnahme, gekürzt oder unvollständig; Bandnummer in den Tags, Sprache, Titel und Band
  in der gesprochenen Ansage, Sprecher; Zweifelsfälle unter «Prüfen» mit allen Befunden), Sammelbände aufteilen, Ablage mit
  Audible-Match, bessere Fassungen ersetzen schlechtere, Papierkorb statt Löschen, E-Books, MP3 zu M4B, Kapitel von Audible,
  nächtliche Prüfung auf Schäden, eigene Ordnerstruktur mit Vorschau (auch wie Libation `Titel [ASIN]`), **Bestand neu ablegen**
  nach dem Schema mit Rücknahme, **ASIN-Abgleich** mit Vorschlägen für besser passende Ausgaben, Metadaten in die Dateien
  schreiben, **Qualitäts-Upgrade**, **Handimport** fremder Ordner mit derselben Prüfung, Mindest-Speicherplatz vor jedem Download,
  auch Indexer, die nur Magnet-Links liefern
- **Für Selbsthoster:** ein Docker-Image, SQLite, Setup-Wizard, alle Verbindungen in der Oberfläche einstell- und prüfbar,
  Anmeldung auch mit dem Audiobookshelf-Konto, API-Schlüssel je Benutzer, MCP-Server für KI-Assistenten (auf Wunsch auch mit
  Trefferwahl), Kennzahlen für Prometheus und Home Assistant, Einladungsseite mit QR-Codes, Oberfläche auf Deutsch, Englisch und Französisch,
  Datums- und Uhrzeitformat wählbar, hell und dunkel, als PWA oder Android-App, Erweiterungen für eigene Quellen. Die Automatik
  ist nach der Einrichtung aus.

**Schnellstart** mit dem fertigen Image:

```sh
docker run -d --name audiobook-wizarrd --restart unless-stopped \
  -p 8790:8790 -e PUID=1000 -e PGID=1000 -e TZ=Europe/Berlin \
  -v "$PWD/abw-data:/data" \
  ghcr.io/moritzfrey95-beep/audiobook-wizarrd:latest
```

Zum Ausprobieren reicht das. Die Bibliotheksordner braucht ABW erst für die Ablage (`-v /pfad/zu/medien:/library-root`).
Für **Unraid** gibt es eine Vorlage in [`unraid/`](unraid/audiobook-wizarrd.xml), Anleitung oben unter *Quick start → Unraid*.
Selbst bauen geht weiterhin mit `git clone`, `.env` aus `.env.example` und `docker compose up -d --build`.

Dann `http://<server>:8790` öffnen. Der Setup-Wizard fragt nach Audiobookshelf (Adresse und Schlüssel, eigener Schritt) und danach nach den Bibliotheken, die du aus einer Liste wählst. Alles andere ist optional.
Nach der Einrichtung ist die **Automatik aus**, bis du sie unter *Verwaltung → Automatik* einschaltest.
Ordner gibst du so an, wie ABW sie im Container sieht. Spracherkennung (Whisper) gibt es mit dem Image `:latest-whisper` oder `ABW_WHISPER=1`.
Die Android-App liegt unter [Releases](../../releases) (`app-v…`) und aktualisiert sich danach selbst.

**Indexer aus Jackett:** Torrent-Indexer laufen über Prowlarr (Usenet-Indexer gehen auch direkt als Newznab). Einen Indexer, den es nur in Jackett gibt, trägst du in Prowlarr als
*Generic Torznab* ein (URL `http://jackett:9117`, API-Pfad aus *Copy Torznab Feed* in Jackett, API-Schlüssel von Jackett,
Kategorie 3030) und hakst ihn danach in ABW unter *Einstellungen → Verbindungen → Prowlarr* an. Meldet die Suche
`HTTPStatusError`, zuerst ins Log von Jackett schauen: Hat die Seite ihre Adresse gewechselt, in Jackett einen anderen
*Site Link* wählen. Nach vielen Fehlern pausiert Prowlarr den Indexer, ein Test in Prowlarr hebt die Pause auf.

**Unterstützen:** ABW ist und bleibt gratis, ohne bezahlte Funktionen. Wer Danke sagen will, kann das auf
[Ko-fi](https://ko-fi.com/audiobookwizarrd) tun, einmalig oder monatlich. Ein Stern auf GitHub oder eine Fehlermeldung hilft genauso.

ABW stellt keine Inhalte bereit und spricht nur mit Diensten, die du selbst betreibst. Lade nur Hörbücher, die du laden darfst.
Lizenz: GPL-3.0.
