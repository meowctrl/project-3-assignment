# Pantry to Plate

A small meal planner with a React frontend and a FastAPI/SQLAlchemy backend.
Sign up, save your pantry, add your own recipes, and see which recipes match
what you have.

## Run locally

In the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
uvicorn app.main:app --reload --app-dir backend
```

In a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open the frontend URL shown by Vite. The API docs are at
`http://localhost:8000/docs`. To run backend tests:

```powershell
cd backend
python -m pytest tests
```

Data is stored in `meal_planner.db`. Set `SECRET_KEY` to a private random value
before deployment; the built-in fallback is for local development only.

## What works

- JWT sign-up, sign-in, session restore, and sign-out.
- Private pantry ingredients: list, add, and delete.
- Private recipes: list, add, and delete.
- Recipe ingredient matches update from the signed-in user's pantry.

Pantry matches compare ingredient names, amounts, and exact units. The simple
recipe form assigns one unit to each ingredient. Unit conversion, password
reset, and meal-calendar planning are not included.
