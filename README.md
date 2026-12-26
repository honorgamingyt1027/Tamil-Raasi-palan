# Daily Tamil Rasi Palan Shorts — ₹0 Automated Pipeline

Fully automated YouTube Shorts generator & publisher for daily **Tamil Rasi Palan** (all 12 Rasis) using 100% free-tier tools.

## Stack & ₹0 Free Limits

| Component | Tool | Current Free Limit |
|---|---|---|
| **Script Generation** | Gemini API (`gemini-2.5-flash`) + built-in Panchangam fallback | Free tier in Google AI Studio (1 call/day needed; fallback needs 0 API keys) |
| **Natural Tamil Voice** | `edge-tts` (`ta-IN-PallaviNeural` / `ta-IN-ValluvarNeural`) | ₹0, no API key required |
| **Ambient Audio** | Pure Python harmonic tanpura bed (`src/audio_bed.py`) | ₹0, 100% royalty-free |
| **Video Rendering** | Pillow + FFmpeg (`libass` / HarfBuzz Tamil shaping) | ₹0, local or GitHub Actions |
| **Daily Scheduler** | GitHub Actions (`00:15 UTC` = `05:45 AM IST`) | Unlimited on public repos / 2,000 min/month on private repos (~90 min/month used) |
| **YouTube Upload** | YouTube Data API v3 (`videos.insert`) | 100 uploads/day dedicated bucket (1 unit/call) |

## YouTube Rules & Important Caveats

1. **Unverified OAuth App Privacy Lock**: Google locks `videos.insert` uploads from unverified Google Cloud projects (created after July 2020) to **`private`** until you pass Google's free API Compliance Audit/Verification. Until verified, the workflow uploads daily as `private` and you can tap **Publish** in YouTube Studio.
2. **7-Day Refresh Token Expiry**: In Google Cloud Console → **OAuth consent screen**, switch Publishing status from **Testing** to **In Production** before generating your refresh token; otherwise the token expires every 7 days.
3. **Inauthentic Content Policy**: YouTube requires distinct daily value rather than identical templated loops. Using `GEMINI_API_KEY` generates fresh, varied Tamil forecasts daily, paired with weekday planetary color themes.
4. **AI / Synthetic Content Disclosure**: Realistic deepfakes or synthetic real-world scenes must be disclosed in YouTube Studio. Stylized zodiac graphics + TTS narration do not trigger realistic-deepfake rules, though you should keep your channel honest and compliant.

## Quick Start (Local Sample)

```bash
cd tamil-rasi-palan
pip install -r requirements.txt
python src/main.py --output-dir output
```

## Automated Daily Setup (GitHub Actions)

1. Push `tamil-rasi-palan/` (and `.github/workflows/daily-rasi-palan.yml` at the repo root) to GitHub.
2. Create a Google Cloud project → enable **YouTube Data API v3** → configure OAuth consent screen (**In Production**) → create Desktop OAuth Client ID (`client_secret.json`).
3. Run once locally to get your permanent refresh token:
   ```bash
   python scripts/get_youtube_token.py --client-secrets client_secret.json
   ```
4. Add these GitHub **Repository Secrets**:
   - `YOUTUBE_CLIENT_ID`
   - `YOUTUBE_CLIENT_SECRET`
   - `YOUTUBE_REFRESH_TOKEN`
   - `GEMINI_API_KEY` (optional, recommended for fresh daily Gemini-written Tamil scripts)
