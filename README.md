# Trellis Lead Finder | Cloud Edition 1.0

A small, private, browser-based research tool for Trellis Media. Designed as the discovery and evidence-collection stage before Lead Intelligence OS V2.0. No paid API key required. Python 3.11 or 3.12 recommended.

## Start on Windows

1. Extract the ZIP. Enable viewing hidden files if needed.
2. Install Python from https://www.python.org/downloads/ if not already installed.
3. Double-click `START_WINDOWS.bat`. The first run installs dependencies and needs internet. Open the local URL shown in the terminal if your browser does not open automatically. Keep the terminal open while using the app.
4. Close the terminal to stop the app. Alternatively run `python -m pip install -r requirements.txt` and `python -m streamlit run app.py --server.address 127.0.0.1`.

## Recommended: deploy free on Streamlit Community Cloud

This avoids running research on your low-spec PC. Cloud free tier has resource limits and can hibernate. It is not an always-on batch service.

1. Create a **private** GitHub repository at https://github.com/new. Name it `trellis-lead-finder`.
2. Upload the extracted source files, including `app.py`, `engine.py`, `requirements.txt`, `v2_schema.csv`, `test_engine.py`, `.gitignore` and `.streamlit/config.toml`. Do not upload your prospect lists, credentials or research exports to GitHub. Do not upload the ZIP itself instead of the extracted files.
3. Visit https://share.streamlit.io/ and sign in; connect the GitHub repository. Select **Create app**, choose your repository and branch, and set the main file to `app.py`. Choose a supported Python 3.11 or 3.12 runtime if offered. Deploy.
4. Confirm the app is private / invite-only in the sharing settings before uploading any business records or performing website requests. Do not operate a public instance; this is a single-user research application, not a hardened multi-tenant service.
5. Open the app URL in Chrome. If the cloud app sleeps, wake it by visiting the app. Download your work before closing the session; data is held in session memory, not a durable cloud database. The archive can be retained for future analysis, but reimport is not a lossless resume of all enrichment fields.

Documentation: https://docs.streamlit.io/deploy/streamlit-community-cloud and https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app

## Use the application

- Choose a US state, an available city or enter another city, and select outdoor living specialties. Five priority states appear first; these are the prior Trellis targeting recommendations, not verified market rankings. Search surrounding suburbs individually; exact administrative boundary is not a metro-wide search.
- Import CSV/XLSX from eligible sources where you have verified commercial reuse permission. The uploader requests the permission basis and optional source URL. Recognized aliases include company/business name/name, city, state, category/industry/niche, website, email, phone, address, Facebook/Instagram and opt-outs. If location/category is missing it goes to review, not assumed. Each row needs provenance to become eligible. The same permission declaration applies to all files in a batch: import separately if their rights differ.
- Use Discover for one bounded OpenStreetMap city query, then Apply selected market and categories in Inspect & enrich. OpenStreetMap is incomplete and does not guarantee contractors; name/category signals are preliminary and may include retail/service businesses that do not construct projects. Results are capped at 500 OSM objects, not a complete census. Public service may throttle cloud IPs or return no results for missing boundaries. No automated retry/bypass. If unavailable, use an authorised business directory export, licensed feed, or independently sourced official business URLs in a CSV.
- Inspect a candidate and open Meta Ad Library, official site search, and social links. Check the match yourself (company, location, official domain), and save notes. No Meta/Instagram/Facebook/Google/Houzz page scraping is performed. Ad status, marketing quality, budgets and usable source media require review; an image count is not evidence of rights or media quality.
- For official business sites only, check site terms/permission, then extract up to three pages. Supports up to five explicitly selected sites per batch. Collects mailto/tel links, site titles, service keywords, contact and portfolio links, social links and image-element counts, with timestamps and evidence URLs. Respects robots.txt, throttles, blocks restricted sites and private IPs, pins resolved public IPs for HTTP/TLS, refuses redirects and inaccessible robots files (except 404/410). If a site redirects, requires JavaScript, blocks requests or lacks a link, use manual review. A successful website fetch does not verify business identity. No emails guessed, no ads or image content analysed automatically, no automatic outreach.
- Export filtered research CSV, all-record archive, review queue and V2-compatible intake CSV. Put the intake and research files in your Trellis workspace for reconciliation with existing records. Do not overwrite the live V2 master database. Ask V2 to independently verify evidence, evaluate creative quality, plausible $1,000/mo fit, recurring media availability, alternative marketing signals, opt-outs, score 85+ and apply maximum top 5% of the agreed eligible batch. This tool does not automatically qualify prospects or enforce the V2 cap by itself.

## Data rights & scope

Houzz US terms and acceptable use policy restrict automated scraping and commercial reuse; Google Maps terms restrict extraction/export. No automated direct scraper or workaround for these providers is bundled. Existing scraped files are NOT automatically authorised. Use only with verified rights or replace them with licensed data / independent first-party research. If you obtain explicit provider authorisation for automated access, implement its documented feed/API under the agreed terms; this build does not provide that adapter.

- https://www.houzz.com/termsOfUse
- https://www.houzz.com/acceptableUsePolicy
- https://developers.google.com/maps/documentation/places/web-service/policies
- © OpenStreetMap contributors, ODbL: https://www.openstreetmap.org/copyright — retain attribution, review share-alike obligations before distributing derived databases.
- https://wiki.openstreetmap.org/wiki/Overpass_API — public resource; use small interactive batches only.

## Test status

`python -m unittest -v test_engine` — 16 offline tests passed in the build environment; `python -m py_compile app.py engine.py` passed. Tests cover data parsing, exact deduplication, suppression, geographic/category filtering, permission holds, OSM query/response parsing, HTML extraction, robots denial, private-network blocking, Excel and V2 CSV export. Streamlit could not be installed in the build environment; no interactive UI, deployed cloud, or live third-party network end-to-end tests were performed. The code is cloud-ready source, not a deployed service. Verify on a small authorised sample before relying on it for acquisition.
