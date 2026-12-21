# AgriGuardian AI – Flask website

## Run locally
1. Install Python 3.10+.
2. Open a terminal in this folder.
3. Run: `python -m pip install -r requirements.txt`
4. Run: `python app.py`
5. Open `http://127.0.0.1:5000`

Create a farmer account first. The registration page generates a Farmer ID. Sign in using that ID or the registered 10-digit phone number.

## Pages
- Farmer login and registration
- Dashboard
- Live Sensors (refreshes every 2.5 seconds)
- Field Analysis (submits values and saves a report)
- Crop Reports
- AI Insights

## ESP32 note
The live sensor screen is wired to `/api/latest-sensor-data`. The included `/api/sensor-data` demo endpoint lets a logged-in user add a sample reading for UI testing. For real ESP32 deployment, replace this demo endpoint with a token-authenticated device bridge and validate/calibrate sensor values. The field recommendations are demonstration rules, not validated agronomic or AI predictions.
