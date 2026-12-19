# Coffee Scheduler demo

Use only fictional data. The API has incomplete role checks and some data may be publicly readable. Use a dedicated database and a unique demo password. Anyone with the shared login can change demo data.

## 1. Prepare GitHub

Merge the deployment branch into main. In [Pages settings](https://github.com/OgurechnayaTeam/coffee-scheduler/settings/pages), select **GitHub Actions** as the build source. GitHub Free requires a public repository for Pages. The workflow skips builds until the API URL is configured.

## 2. Create the database

1. Open [Neon](https://console.neon.tech/) and create a Free project for the demo. Choose a region near your Render service.
2. Select **Connect**, choose the demo database and its owner, and copy the direct PostgreSQL connection string. Keep the full URL including the password and SSL parameters. Omit any psql command and enclosing quotes.
3. Save it privately for Render. Never put it in the frontend or GitHub variables.

## 3. Deploy Django

1. In [Render](https://dashboard.render.com/), choose **New → Blueprint** and connect OgurechnayaTeam/coffee-scheduler. Select main and the root render.yaml file.
2. Confirm the preview shows one Free web service. Use a unique service name if prompted. Render generates the Django secret and provides the hostname. For a fork or custom domain, update DJANGO_CORS_ALLOWED_ORIGINS to the exact HTTPS Pages origin without a path or trailing slash.
3. Supply DATABASE_URL from Neon and DEMO_PASSWORD with a unique, disposable password. Apply the Blueprint.
4. Check the logs for migrations, six seeded accounts and Gunicorn startup. Copy the actual public HTTPS service URL. Open /health/ on that host and expect {"status":"ok"}. This checks the web process. Signing in below checks the database.
5. After the first successful deploy, remove DEMO_PASSWORD in Render's Environment settings to skip seeding on future starts. Existing passwords remain unchanged. Repeated seeding skips a complete dataset and fails if only some demo accounts exist.

## 4. Publish React

1. Open [Actions variables](https://github.com/OgurechnayaTeam/coffee-scheduler/settings/variables/actions) and create a **repository variable** named VITE_API_BASE_URL. Set it to your actual Render URL ending in /api, such as https://coffee-scheduler-api.onrender.com/api. This value is public.
2. In **Actions → Deploy demo to GitHub Pages → Run workflow**, select main and run. Repeat this after changing the variable. Frontend updates on main trigger builds automatically.
3. Visit [Coffee Scheduler](https://ogurechnayateam.github.io/coffee-scheduler/). Sign in as demo_manager using the initial DEMO_PASSWORD. Check the schedule for the week of first deployment, then sign out and try demo_anna. No Django administrator is created.

## Troubleshooting

- Allow time for a sleeping free service to wake. Open /health/ before presenting.
- If login fails, check the browser network panel for requests to the Render host at /api/login/. Verify the Pages origin in Render and rebuild Pages after correcting the API URL.
- If migration fails, check the Neon URL and SSL parameters in Render. Keep the database credentials private.
- For a fresh dataset on a later date, connect a new empty demo database and set DEMO_PASSWORD before restarting. This preserves the old database.
