# KhabarViews

**News that informs. Views that matter.**

A fast, ad-ready news and opinion website. No WordPress or database, and free to host on GitHub Pages.

## What's inside
- `site.json`: the site name, address, email, AdSense ID and sections. **Edit this first.**
- `content/articles/`: one file per story. Copy `_TEMPLATE.html` to start a new one.
- `content/pages/`: About, Contact, Privacy policy, Terms, Disclaimer and Editorial policy.
- `static/`: the design (CSS and JS) and `static/logo/`, the full logo kit.
- `build.py`: turns all of the above into the finished site in `public/`.
- `.github/workflows/pages.yml`: rebuilds and publishes the site on GitHub Pages every time you push.

Sections: India, Views, UPSC Current Affairs, World, Business, Tech, Sports, Entertainment, Comedy, Books and Explainers.

## Publish on GitHub Pages (one time)
1. On GitHub, create a new **public** repository named `KhabarViews`. Leave it empty: don't add a README.
2. Upload the contents of this folder. You can let Claude push it for you, or run:
   ```
   git init && git add . && git commit -m "KhabarViews site"
   git branch -M main
   git remote add origin https://github.com/viewskhabar-tech/KhabarViews.git
   git push -u origin main
   ```
3. In the repo, go to **Settings → Pages → Build and deployment → Source** and choose **GitHub Actions**.
4. Open the **Actions** tab. After the "Publish site" run turns green (about 1 minute), the site is live at
   **https://viewskhabar-tech.github.io/KhabarViews/**

After that, every push publishes automatically.

## Write a story
1. Copy `content/articles/_TEMPLATE.html` to `content/articles/your-story-slug.html`. The file name becomes the web address.
2. Fill in the top lines: `title`, `summary`, `date`, `category` (india, views, world, business, tech, sports, entertainment or explainers) and `tags`. Set `draft: no`.
   - `featured: yes` puts the story in the big homepage slot. `trending: yes` puts it in the Top stories list for three days.
   - For opinion pieces, use `category: views` and start with "Opinion:" in the title.
   - Columns: `column: bollywood-gupshup` puts an Entertainment story in the **Bollywood Gupshup** box at the top of the Entertainment page and on `/column/bollywood-gupshup.html`. Add more columns under `columns` in `site.json`. Gupshup items must be based on published reports or on-record announcements, with sources linked: no unverified rumours.
   - Comedy series: comedy stories can set `column:` to one of the seven weekly series in `site.json` (`pammi-aunty` Mon, `parivaar-group` Tue, `breaking-ticker` Wed, `raju-ki-tapri` Thu, `daftar-diaries` Fri, `society-group` Sat, `chintu-samjhaata-hai` Sun). Series stories get "previous / next episode" links, and the Comedy page shows the weekly timetable. The cast lives in `content/articles/shanti-kunj-comedy-cast-meet-the-characters.html`.
   - Fufa ji running gag: every comedy story sets `fufa:`, one line on why Fufa ji is upset today (fictional, gentle, tied to the day's piece). It shows under the story, at the top of the Comedy page and in the sidebar of Comedy pages, numbered as "Naraazgi Meter Day N".
   - Comedy scenes (from 25 December 2026): one situation per story that builds to a twist. Wrap it in `<div class="scene">` and put `<!--more-->` after it; the newest three scenes then show in full on the Comedy page. Formats: notice board (`<div class="board" data-reveal="Agla notice">`, one `<p><b>time</b> text</p>` per notice), cartoon strip (`<div class="strip">` with four square images) and chat photos (`<p class="msg me ph"><img></p>`). `data-reveal` shows lines one tap at a time. The title and summary must not give the ending away.
   - Satire label: a comedy story without a `<p class="satire-note">` gets "Comedy / satire. Yeh khabar nahi hai." at the top. For a true funny-news story set `real_news: yes`, which turns that label off.
   - Punchlines: in comedy, put the answer line in `<p class="punch">`. The ad never goes between a setup and its punchline, and every punchline, ticker line and `ol.jokes` item gets its own WhatsApp share link.
   - Headlines: `title` is the hook headline shown on the page and cards. `seo_title` (about 60 characters, main keyword first) is what Google shows, and `meta_description` (120 to 155 characters) is the Google snippet. Hooks must be true to the story: no clickbait, no invented numbers or quotes.
   - Thumbnail (required): every story needs `image`, `image_alt` and `image_credit`. See **Thumbnails** below.
3. Write the story below the `---` line in simple HTML: `<p>`, `<h2>`, `<ul>`, `<a>`.
4. Commit and push. You can do it in the GitHub website editor too, and the site rebuilds itself.

To preview on your computer, run `python3 build.py`, then `cd public && python3 -m http.server`.
The local preview works at the domain root, so for a local test set `url` in `site.json` to `http://localhost:8000`.

**Before you go live:** the 8 starter stories are marked `sample: yes` and show a yellow notice. Rewrite them in your own words with your own sources, then remove the `sample: yes` line, or delete them. Replace the bracketed placeholder on the About page with your real bio.

## UPSC Current Affairs (daily)
- One story a day with `category: upsc`, slug `upsc-current-affairs-<d>-<month>-<yyyy>` (for example `upsc-current-affairs-10-december-2026`).
- Layout: "Today at a glance", then one `<h2>` per item labelled by GS paper ("1. GS2 Polity: ..."), each with **What happened**, `<h3>Prelims facts</h3>` and `<h3>Mains angle</h3>`, sources linked; then practice prelims MCQs with answers, mains questions, and an essay/ethics thought.
- Write everything in our own words from official releases (PIB, ministries, RBI, UN bodies) and news reports. Never copy coaching-institute notes.
- Thumbnail: run `python3 tools/upsc_thumbnail.py 2026-12-10 "GS2|Polity|Short headline" "GS3|Economy|Short headline" ...` and paste the `image`, `image_alt` and `image_credit` lines it prints.
- PDF: sections with `"pdf": true` in `site.json` get a free PDF of every story at `/pdf/<slug>.pdf` and a **Download PDF** button. `build.py` makes it with fpdf2 (the GitHub workflow installs it), so there is nothing extra to commit.
- `"nav"` on a section sets a shorter name for the menu.

## Thumbnails (every story must have one)
`build.py` stops with an error if a published story has no `image:`, no `image_alt:` or no `image_credit:`, or if a local image file is missing. That keeps homepage cards, section pages and social share previews (`og:image`) from ever showing a blank box.
- **Every section except Comedy and UPSC needs a real photo, not a drawing.** Drawn pictures on hard news made the site look fake, so `build.py` stops if a story dated 31 December 2026 or later uses one.
- **How to find one:** `python3 tools/find_photo.py category "Person or place name"` lists free-licence photos from Wikimedia Commons and saves a preview sheet to look at. `python3 tools/find_photo.py use "File:Name.jpg"` checks the licence and prints the `image`, `image_credit` and `image_source` lines. If Commons is busy, `python3 tools/find_photo.py library cricket` lists photos already used here that can be used again.
- **Pick an honest picture:** the main person, place, building or object in the story. It must not suggest something that is not true: no photo of a different disaster, no recognisable private person beside a story about crime, illness, debt or fraud. Old or general pictures say "File photo" in the credit, and `image_alt` describes what the photo really shows.
- **Bollywood Gupshup:** a free-licence photo of a star named in that day's column, taken at a public event. Never pair a star's photo with a court case, illness or another negative item.
- **No drawn maps of India.** A simplified outline can show the borders wrongly. If a story needs a map, use the official Survey of India one.
- **Comedy:** always an original cartoon, never a real person's photo in a joke.
- **UPSC:** the plain title card from `tools/upsc_thumbnail.py`.
- **Your own photo:** put it in `static/img/` (16:9, about 1600×900, PNG or JPG) and write `image: /static/img/name.jpg` and `image_credit: Photo: KhabarViews`.
- Don't use photos copied from news sites, film posters or Google Images.
- Speed: always commit the full-size 1600×900 file. When `build.py` runs with Pillow installed (the GitHub workflow installs it), it makes small 480px and 960px WebP copies in `public/static/img/_r/` for cards and the story picture, and keeps the full file for social shares and Google Discover. Without Pillow the site still builds and uses the full file.

## Custom domain (khabarviews.com) later
1. Buy `khabarviews.com` (and `.in` if you like) from any registrar.
2. In `site.json`, set `"url": "https://www.khabarviews.com"` and `"custom_domain": "www.khabarviews.com"`, then push.
3. In the repo go to **Settings → Pages → Custom domain**, enter `www.khabarviews.com`, and add the DNS records GitHub shows you at your registrar: a CNAME from `www` to `viewskhabar-tech.github.io`, plus the four A records for the bare domain. Then tick **Enforce HTTPS**.

## Google Search, AdSense and earning
- **Search Console:** add the site, then submit `sitemap.xml` and `news-sitemap.xml`.
- **AdSense:** apply once you have about 25 or more original stories and a custom domain. AdSense can't be used on a github.io address. Put your `ca-pub-...` ID in `site.json` → `adsense_client` and push. Turn on **Auto ads**, or paste ad slot IDs into `ad_slots` to show the 6 fixed ad units (nothing shows until they are set). `ads.txt` is created for you.
- **Contact form and newsletter:** create free forms (Formspree for contact, Buttondown or Mailchimp for the newsletter) and put their URLs in `contact_form_action` and `newsletter_action`.
- **What earns on news sites:** original reporting, explainers and clearly labelled opinion. Google demotes rewritten or AI-spun copies of other outlets' stories, and AdSense rejects "low-value content". Publish regularly, link your sources and correct mistakes openly.

## Logo kit (`static/logo/`)
`logo-light.svg` / `logo-dark.svg` (wordmark), `logo-tagline-*.svg/png`, `logo-icon*.svg`, `favicon.svg`, `icon-180/512.png`, `og-image.png` (social share card, 1200×630), and `logo-trademark.jpg` / `logo-trademark-bw.jpg` (high-res, for a trademark filing).
