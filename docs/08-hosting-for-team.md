# Hosting & Live Demo Sharing for the Team (Zero Cost)

AgriSentinel AI serves both the **Extension Officer Console** (`/`) and the **4-Slide Pitch Deck** (`/pitch/`) from a single FastAPI process. Below are two 100% free ways to share the live demo with team members or judges—no credit card or paid tier required.

---

## Option A: Instant Share from Your Laptop (Fastest for Demo Day)

Run the server locally in one terminal:

```bash
cd agrisentinel
uvicorn agrisentinel.api.main:app --host 0.0.0.0 --port 8010
```

Then share it using either **Cloudflare Quick Tunnel** (works anywhere) or **Local Wi-Fi LAN** (same network):

### A1. Public HTTPS URL via Cloudflare Quick Tunnel (Free, No Account)
1. Install `cloudflared` (one-time):
   - Windows: `winget install Cloudflare.cloudflared`
   - macOS: `brew install cloudflared`
   - Linux: see Cloudflare's `cloudflared` package repo
2. In a second terminal, run:
   ```bash
   cloudflared tunnel --url http://127.0.0.1:8010
   ```
3. Copy the printed `https://*.trycloudflare.com` URL and share it with the team:
   - Console: `https://<random>.trycloudflare.com/`
   - Pitch Deck: `https://<random>.trycloudflare.com/pitch/`
   - Health check: `https://<random>.trycloudflare.com/health`

> Note: The URL stays live only while your laptop and `cloudflared` terminal remain open.

### A2. Same Wi-Fi / Hotspot (Offline-Friendly)
1. Find your laptop's local IP (`ipconfig` on Windows, `ip a` / `ifconfig` on Linux/macOS), e.g., `192.168.43.10`.
2. Team members on the same Wi-Fi/hotspot open:
   - Console: `http://192.168.43.10:8010/`
   - Pitch Deck: `http://192.168.43.10:8010/pitch/`

---

## Option B: Persistent Free URL on Render (Free Tier, $0)

The repository includes a root [`render.yaml`](../render.yaml) configured for Render's **free** Docker web service (`plan: free`, `healthCheckPath: /health`, and auto-generated `AGRI_API_TOKEN`).

1. Push this repository to a GitHub/GitLab repo.
2. Sign in to [Render](https://render.com) (free account, no credit card required for free web services).
3. Click **New +** -> **Blueprint** (or **Web Service**), connect your repo, and Render will automatically detect `render.yaml`.
4. Click **Apply** to deploy. Once the build finishes, Render gives you a persistent URL like `https://agrisentinel-ai.onrender.com`:
   - Console: `https://agrisentinel-ai.onrender.com/`
   - Pitch Deck: `https://agrisentinel-ai.onrender.com/pitch/`

> Note: Render's free tier spins down after ~15 minutes of inactivity. The first request after idle takes ~30–50 seconds to wake up; open the URL 1 minute before presenting to judges.
