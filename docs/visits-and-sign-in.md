# Counting visits and signing in

Asked for by the user on 2026-12-28: "I also want people to be able to sign in and save locations etc, i also want to see who visits my site". Saved places, the fishing log and the letter work with no account (`scripts/map_saved.js`, `scripts/map_triplog.js`). This page holds the two things that need an account of the user's: a visit counter and an optional sign-in. Both are in the code and switched off. Facts below were read on 2026-12-28 on the pages linked.

## 1. Visits

**It can't tell you who someone is.** A counter shows how many visits, which pages, which country, which kind of device and which site sent them. It can't show a name. Only a person who signs in can be known, and then only by what they gave.

| | GoatCounter (picked) | Cloudflare Web Analytics | Umami Cloud | Simple Analytics |
|---|---|---|---|---|
| Cost | Free "for reasonable public usage"; donations asked | Free | Free to 100,000 events a month, 1 site | Free for hobby sites, with their badge on the site |
| History | No limit stated | 6 months; after 7 days only about 10 % of the visits are kept and the rest estimated | 6 months | 1 month |
| Cookies, banner | None; they say a consent notice is probably not needed | None | None; "no cookie banners required" | None |
| What it keeps of a visitor | Browser, system, screen, language, place from the internet address, page, the site they came from. Not the address itself | Page, country, browser, system, device, the site they came from | not read | not read |
| Repeat visits | One person's reloads within 8 hours are one visit | "Visit" is not defined on the pages read | not read | not read |
| Someone else's script on our pages | None: we ask for one tiny picture | Yes, theirs | Yes | Yes |
| Fits this site | Counts the page we name, so never where on the map a person looks | Follows the page's address "for every route change"; our maps rewrite theirs at every move. Can't be held to `/streams/` on a shared host name | As Cloudflare | As Cloudflare |

Why GoatCounter: it is free with no end date on the history, needs no script of theirs on the pages, and gets only what we choose to send.
Sources: goatcounter.com (home, help/terms, help/gdpr, help/privacy, help/sessions, help/pixel), developers.cloudflare.com/web-analytics (get-started, faq, limits, data-metrics), umami.is/pricing, simpleanalytics.com/pricing.

**What is sent, and what is not:** at the end of `scripts/web/offline.js`, which every page of the site loads. Once per page: its address without the part after `?` or `#`, its title, the screen's size, and the other site the visitor came from. Never the spot on the map, a saved place, a search or a pin. Nothing for browsers that ask not to be tracked, or with no connection.

### Your steps (about 5 minutes)

1. Open https://www.goatcounter.com/signup
2. "Account name": a short name with no spaces, for example `mymaps`. It becomes the address of your counter, `mymaps.goatcounter.com`. "Site domain": `alexanderswann.github.io`. Then your email and a password of your own, and press the button to sign up.
3. Open the email they send and click its link.
4. Tell Claude only the account name. Never the password.
5. Claude puts the name in one line (`const SITE = ""` at the end of `scripts/web/offline.js`), on the test site first.
6. So your own visits don't count: on each of your devices open https://alexanderswann.github.io/streams/#dont-count-me once. (`#count-me` turns it back on. The Home Screen app is separate from Safari, so do it in both.)
7. To look at the numbers: `https://<your account name>.goatcounter.com`, signed in.

The test site's visits show as `/streams-test/...`, the real maps' as `/streams/...`.

### A line for the credits page, when it is switched on

> We count visits with GoatCounter: which page was opened, a rough location, and the kind of device. No cookies, no names, and not where on the map you look. Browsers that ask not to be tracked aren't counted.

## 2. Signing in (optional)

**The maps never need it.** With no account everything works, saving included. Signing in does one thing: the same places, gauges and trips on each of a person's devices.

| | Firebase (picked) | Supabase |
|---|---|---|
| Free limits | 50,000 people a month; 1 GB stored; 50,000 reads and 20,000 writes a day. No card asked for; at a limit it stops until the next day, it doesn't bill | 50,000 people a month; 500 MB stored; 5 GB sent a month; 2 projects |
| When nobody uses it | No pause stated on the pages read | **Paused after 7 days of low use.** The owner gets an email and must start it again, within a year |
| Signing in | With a Google account; no password for us to look after | The same, or a link by email. Its own email only goes to the project's team; others need a mail service added |
| Deleting an account | The person does it on the map; no server of ours needed | No way for the person to do it from a page is stated on the pages read; it would need a small server |
| Where it is kept | The database where you choose. The sign-in part "only from US data centers" | Where you choose |
| What they keep | Email; the internet address for "a few weeks" | not read |

Why Firebase: this site is quiet in winter, and Supabase would stop. A deletion also has to be the visitor's own to do. (Left out: keeping the list in each person's own Google Drive. We would hold nothing at all, but Google's permission for that lasts about an hour, so people would be asked again on almost every visit.)
Sources: firebase.google.com (pricing, docs/firestore/quotas, support/privacy, docs/projects/api-keys, docs/auth/web/google-signin, docs/firestore/quickstart, docs/firestore/security/get-started), cloud.google.com/identity-platform (REST), supabase.com (pricing, docs), support.google.com/cloud/answer/15549945 and 15549257.

### What is kept, where, and how it is deleted

| What | Where | Deleted by |
|---|---|---|
| Places, gauges and trips (names, notes, spots, dates) | On the device. If signed in, also as one record in your Firebase project (Firestore, `people/<id>`) | The device: Delete in the list. The record: "Delete account" |
| Google email address, an id, and when they signed in | Your Firebase project (Authentication) | "Delete account". Google removes it from its backups within 180 days |
| The internet address they signed in from | Google's log | Google, after a few weeks |
| The letter to a landowner | Nowhere: never kept, never sent | |

- **To delete an account:** Saved places, "Account", "Delete account". The record and the account go at once. What is on the device stays there until it is deleted there. Other devices are signed out the next time they sync.
- **If someone writes to you instead:** in the Firebase console delete their row under Authentication, Users, and the record with the same id under Firestore, `people`.
- **Who can see it:** each person sees only their own (the rules in `tools/signin/firestore.rules`). You, as the owner of the project, can see everything, notes included. The map says so before anyone signs in.

### How it works, in short

`scripts/map_signin.js`; its first lines tell more. Google's own page asks for the account and sends the browser back to `lib/streams/signin.html`. No script of Google's runs on the maps. Lists are joined thing by thing: a change on one device wins over none on the other; two changes, the later wins; deleted here but changed there, it stays. With no signal nothing changes for the visitor, and it syncs later.

### Your steps (about 20 minutes)

The buttons' names are from Google's help pages; Google renames them now and then.

1. Open https://console.firebase.google.com and sign in with the Google account that should own this. Press the button to create (or "Add") a project. Name: `stream maps`. Turn Google Analytics off. Stay on the free plan, "Spark": it asks for no card.
2. In the left menu open "Security", "Authentication", then the "Sign-in method" tab. Choose "Google", switch it on, pick your email as the support email, and press "Save". (Visitors see the support email on Google's page: use one you don't mind showing.)
3. In the left menu open "Databases & Storage", "Firestore", and press "Create database". Location: one in the United States (it may not be possible to change later). Choose "Production mode". Press "Create".
4. On the same page open the "Rules" tab. Delete what is there, paste in the whole of `tools/signin/firestore.rules`, and press "Publish". **Don't skip this one:** it is what keeps one person out of another's list.
5. Open the gear, "Settings", "General". Under "Your apps" add a web app (the `</>` sign), nickname `maps`, without Hosting. Copy two values from what it shows: `apiKey` and `projectId`.
6. Open https://console.cloud.google.com/auth/clients and choose the same project at the top. Open the web client that Firebase made. Under "Authorized redirect URIs" add these two, letter for letter, and save:
   - `https://alexanderswann.github.io/streams-test/lib/streams/signin.html`
   - `https://alexanderswann.github.io/streams/lib/streams/signin.html`

   Copy the "Client ID" (it ends in `.apps.googleusercontent.com`). Leave the "Client secret" where it is.
7. Open https://console.cloud.google.com/auth/audience . If it says "Testing", press "Publish app", so that anyone with a Google account can sign in.
8. Open https://console.cloud.google.com/apis/credentials and then "Browser key (auto created by Firebase)". Limit it to the website `https://alexanderswann.github.io/*`, and save.
9. Give Claude the three values: `apiKey`, `projectId`, Client ID. These three are made to be public; they end up in the page. Never the client secret or a password.

Claude then puts them in one line (`const FIREBASE = {key: "", project: "", client: ""}` in `scripts/map_signin.js`), on the test site first, and tries it there with you: Google can take from 5 minutes to a few hours to accept step 6. To switch it off again, that line is emptied. People keep what is on their devices.

### Words for the credits page, when it is switched on

> Signing in is optional. If you do, your Google email address and the places, gauges and trips you save are kept with Google Firebase so your devices match. Google also logs the internet address you sign in from for a few weeks. The person who runs these maps can see what is kept; it isn't sold or shared. To delete it all: Saved places, Account, Delete account.
