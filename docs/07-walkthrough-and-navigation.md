# AgriSentinel AI — Walkthrough & Navigation Guide

## Project Location
`C:\Users\user pc\Desktop\2026\IHUB_Egerton_Hackathon`

## 1. Run the Live Extension Officer Console (Web Demo + API)
1. Open a terminal in `C:\Users\user pc\Desktop\2026\IHUB_Egerton_Hackathon`.
2. Run:
   ```powershell
   $env:PYTHONPATH="C:\Users\user pc\Desktop\2026\IHUB_Egerton_Hackathon\agrisentinel"
   python -m uvicorn agrisentinel.api.main:app --host 127.0.0.1 --port 8010
   ```
3. Open `http://127.0.0.1:8010` in your browser.
4. Use **Synthetic Demo** offline during the pitch (guaranteed zero Wi-Fi risk), or switch to **Live Open-Meteo** when online.

## 2. Open the 4-Slide Egerton Pitch Deck
- **Browser presenter mode**: Open `C:\Users\user pc\Desktop\2026\IHUB_Egerton_Hackathon\pitch-deck\index.html` (navigate with `ArrowLeft` / `ArrowRight` or keys `1`–`4`).
- **Ready-to-submit PDF**: `C:\Users\user pc\Desktop\2026\IHUB_Egerton_Hackathon\pitch-deck\AgriSentinel_AI_Pitch_Deck.pdf` (4 slides, 16:9).

## 3. Run the Automated Test Suite
```powershell
python -m unittest discover -s agrisentinel/tests -t agrisentinel -v
```
