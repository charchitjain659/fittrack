# FitTrack AI — Fitness & Diet Recommendation System

## Project Structure
```
fittrack/
├── app.py                  ← Flask backend (routes, models, logic)
├── requirements.txt        ← Python dependencies
├── templates/
│   ├── base.html           ← Shared navbar/layout
│   ├── index.html          ← Landing page
│   ├── register.html       ← Signup with full profile form
│   ├── login.html          ← Login page
│   └── dashboard.html      ← Main dashboard (all tabs)
└── static/
    ├── css/style.css       ← All styling
    └── js/main.js          ← Tab switching + Chart.js charts
```

## Setup & Run

### 1. Install Python (3.9+)
Download from https://python.org

### 2. Install dependencies
```bash
pip install -r requirements.txt
```

### 3. Run the app
```bash
python app.py
```

### 4. Open in browser
```
http://127.0.0.1:5000
```

## Features
- Register/Login with secure password hashing
- BMI, BMR, TDEE calculation
- Gym or Home workout plans (Fat Loss / Bulking)
- Indian Veg / Non-Veg weekly diet plans
- Daily logging (weight, water, calories, workout)
- Chart.js progress graphs (weight + calorie balance)
- Points, levels, and 6 unlockable badges
- Smart plan adjustment based on last 3 logs
- PDF weekly report download (FPDF2)
- SQLite database (auto-created on first run)

## Database
SQLite file `fittrack.db` is auto-created in the project folder on first run.
No setup needed.

## Tech Stack
- Backend: Python + Flask + Flask-SQLAlchemy
- Database: SQLite
- Frontend: HTML5 + CSS3 + JavaScript
- Charts: Chart.js (CDN)
- PDF: fpdf2

## Future Scope
- Switch SQLite → MySQL for production
- Add mobile responsiveness (already partially done)
- Add workout reminder emails (Flask-Mail)
- Add wearable API integration
