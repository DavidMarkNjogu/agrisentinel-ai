# Hosting AgriSentinel AI for Team Members (No Docker Required)

Team members only need a browser and a clean HTTPS link—no Docker, Python, or local setup required on their side.

One hosted link serves both views:
- **Extension Officer Console**: `https://<your-url>/`
- **4-Slide Pitch Deck**: `https://<your-url>/pitch/`

---

## Option 1: Persistent Free URL on Render (No Docker, ~2 minutes)
[render.yaml](../render.yaml) is configured for Render's **free Python runtime** (`plan: free`, zero Docker).

1. Push this repository to GitHub (using `gh repo create` or `git push`).
2. Go to [dashboard.render.com](https://dashboard.render.com) (free account, no card required for free web services).
3. Click **New +** -> **Blueprint**, select your GitHub repo, and click **Apply**.
4. Share the generated `https://agrisentinel-ai.onrender.com` link (and `.../pitch/` for slides) with your team.
   - *Note*: Free Render services sleep after 15 minutes of inactivity and take ~30 seconds to wake on the first request.

---

## Option 2: Instant Temporary URL Right Now (Zero Signup, Built-in Windows SSH)
If you want team members to view it immediately from your laptop:

1. Start the app locally:
   ```powershell
   $env:PYTHONPATH="C:\Users\user pc\Desktop\2026\IHUB_Egerton_Hackathon\agrisentinel"
   python -m uvicorn agrisentinel.api.main:app --host 127.0.0.1 --port 8010
   ```
2. In a second PowerShell window, run:
   ```powershell
   ssh -R 80:127.0.0.1:8010 nokey@localhost.run
   ```
3. Copy the `https://...lhr.life` URL printed in the terminal and send it to your team. (Stays live as long as that terminal stays open.)
