import os


DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./meal_planner.db")
SECRET_KEY = os.getenv("SECRET_KEY", "local-development-secret-change-before-deploying")
ACCESS_TOKEN_MINUTES = int(os.getenv("ACCESS_TOKEN_MINUTES", "60"))
FRONTEND_ORIGIN = os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")
