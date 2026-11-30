# Moving SurgiFeed to your own domain or paid hosting

The site is plain static files in the `site/` folder. All links inside it are relative, so it works under any domain or sub-folder with no code change.

## Option A: keep GitHub Pages, add your own domain (cheapest)
1. Buy a domain (any registrar).
2. In the repo: Settings > Pages > Custom domain, type the domain, save.
3. At the registrar add the DNS records GitHub shows (a CNAME for `www`, and A records for the bare domain). Wait up to a few hours.
4. Tick "Enforce HTTPS" in Settings > Pages.
The daily update keeps working unchanged.

## Option B: Cloudflare Pages (free plan, any domain)
1. Create a Cloudflare account, Workers & Pages > Create > Pages > Connect to Git, choose this repo.
2. Build command: leave empty. Build output directory: `site`.
3. Add your custom domain in the Pages project. Cloudflare gives the DNS records.
4. Keep the GitHub Action: it commits fresh data every day and Cloudflare redeploys on every commit. You can then delete the deploy-pages steps from `.github/workflows/daily.yml` (the last 3 steps) if you no longer use GitHub Pages.

## Option C: any paid web host (cPanel, Netlify, Vercel, S3, a VPS)
1. Upload the contents of `site/` to the web root (or connect the repo and set the publish folder to `site`).
2. The daily data refresh still runs in GitHub Actions. Add a last step to the workflow that uploads `site/` to your host (FTP/rsync/host API), or point the host at the repo so it redeploys on each data commit.
3. No server code, database or special settings are needed. Serve over HTTPS (needed for offline mode and "install as app").

## After moving
- Edit `site/config/site.json`: set `repo_url` and any texts that mention the old address.
- If you keep using the service worker, bump `VERSION` in `site/sw.js` once so phones fetch the new files.
- If you want an NCBI API key (more PubMed requests per second): create a free NCBI account, make a key, add it as the repo secret `NCBI_API_KEY`. Not required at the current volume (about 100 requests a day).

## AI summaries (optional, off by default)
The site works fully without AI. To switch AI on later, create a small proxy (for example a Cloudflare Worker) that holds the AI API key and answers a POST with the summary, then put its URL in `site/config/site.json` under `ai.endpoint`. Free-tier limits change often, so the no-AI summary stays as the fallback.
