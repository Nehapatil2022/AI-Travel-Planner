# AI Travel Planner

A Flask project with user registration, login, trip planning, admin views, JSON-file storage, and a browser chatbot for saved travel plans.

## Features

- User register, login, logout
- After login: create trip plans and view "My Trips"
- Delete own trips
- Admin login with user and trip views
- JSON database files in `data/users.json` and `data/trips.json`
- Chatbot that answers about saved trips, budgets, dates, itineraries, and travel sources

## Run

```powershell
pip install -r requirements.txt
python app.py
```

Open:

```text
http://127.0.0.1:5000
```

## Admin Login

Default credentials:

```text
username: admin
password: admin123
```

You can change them with environment variables:

```powershell
$env:ADMIN_USERNAME="admin"
$env:ADMIN_PASSWORD="your-password"
python app.py
```

For production, also set `FLASK_SECRET_KEY`.
