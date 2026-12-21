from functools import wraps
from typing import Callable

import jwt
from flask import Blueprint, current_app, g, jsonify, make_response, request
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.models import PantryItem, Recipe, RecipeIngredient, User
from app.schemas import (
    Credentials,
    PantryItemInput,
    PantryItemRead,
    RecipeInput,
    RecipeRead,
    UserRead,
)
from app.security import ALGORITHM, create_access_token, hash_password, verify_password


api = Blueprint("api", __name__, url_prefix="/api")
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def get_db() -> Session:
    if "db" not in g:
        g.db = current_app.extensions["session_factory"]()
    return g.db


def error(detail: str, status: int):
    return jsonify(detail=detail), status


def validate(schema):
    try:
        return schema.model_validate(request.get_json(silent=True))
    except ValidationError as exc:
        message = exc.errors()[0].get("msg", "Invalid request data.")
        return error(message.removeprefix("Value error, "), 422)


def authenticated(view: Callable):
    @wraps(view)
    def wrapped(*args, **kwargs):
        token = request.cookies.get("access_token")
        if not token:
            return error("Authentication required.", 401)
        if (
            request.method not in SAFE_METHODS
            and request.headers.get("X-Requested-With") != "XMLHttpRequest"
        ):
            return error("CSRF validation failed.", 403)

        try:
            payload = jwt.decode(token, current_app.config["SECRET_KEY"], algorithms=[ALGORITHM])
            user_id = int(payload["sub"])
        except (jwt.PyJWTError, KeyError, TypeError, ValueError):
            return error("Authentication required.", 401)

        user = get_db().get(User, user_id)
        if user is None:
            return error("Authentication required.", 401)
        g.current_user = user
        return view(*args, **kwargs)

    return wrapped


def user_json(user: User) -> dict:
    return UserRead.model_validate(user).model_dump()


def set_auth_cookie(response, user: User):
    token = create_access_token(user.id)
    response.set_cookie(
        "access_token",
        token,
        max_age=current_app.config["ACCESS_TOKEN_MINUTES"] * 60,
        httponly=True,
        secure=current_app.config["COOKIE_SECURE"],
        samesite=current_app.config["COOKIE_SAMESITE"],
        path="/api",
    )
    return response


def recipe_json(recipe: Recipe, stock: dict[tuple[str, str], float] | None = None) -> dict:
    stock = stock or {}
    required: dict[tuple[str, str], float] = {}
    names: dict[tuple[str, str], str] = {}
    counts: dict[tuple[str, str], int] = {}
    for ingredient in recipe.ingredients:
        key = (ingredient.name.casefold(), ingredient.unit.casefold())
        required[key] = required.get(key, 0) + ingredient.quantity
        names[key] = ingredient.name
        counts[key] = counts.get(key, 0) + 1
    missing_keys = {key for key, quantity in required.items() if stock.get(key, 0) < quantity}
    recipe_data = RecipeRead.model_validate(
        {
            "id": recipe.id,
            "name": recipe.name,
            "instructions": recipe.instructions,
            "ingredients": recipe.ingredients,
            "matches": sum(count for key, count in counts.items() if key not in missing_keys),
            "missing": [names[key] for key in required if key in missing_keys],
        }
    )
    return recipe_data.model_dump()


@api.post("/auth/signup")
def signup():
    data = validate(Credentials)
    if isinstance(data, tuple):
        return data
    db = get_db()
    user = User(email=data.email, password_hash=hash_password(data.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return error("Email is already registered.", 409)
    db.refresh(user)
    response = make_response(jsonify(user=user_json(user)), 201)
    return set_auth_cookie(response, user)


@api.post("/auth/login")
def login():
    data = validate(Credentials)
    if isinstance(data, tuple):
        return data
    user = get_db().scalar(select(User).where(User.email == data.email))
    if user is None or not verify_password(data.password, user.password_hash):
        return error("Email or password is incorrect.", 401)
    return set_auth_cookie(make_response(jsonify(user=user_json(user))), user)


@api.get("/auth/me")
@authenticated
def me():
    return jsonify(user_json(g.current_user))


@api.post("/auth/logout")
@authenticated
def logout():
    response = make_response("", 204)
    response.delete_cookie(
        "access_token",
        path="/api",
        secure=current_app.config["COOKIE_SECURE"],
        httponly=True,
        samesite=current_app.config["COOKIE_SAMESITE"],
    )
    return response


@api.get("/pantry")
@authenticated
def list_pantry():
    items = get_db().scalars(
        select(PantryItem)
        .where(PantryItem.owner_id == g.current_user.id)
        .order_by(PantryItem.name)
    )
    return jsonify([PantryItemRead.model_validate(item).model_dump() for item in items])


@api.post("/pantry")
@authenticated
def add_pantry_item():
    data = validate(PantryItemInput)
    if isinstance(data, tuple):
        return data
    db = get_db()
    existing = db.scalar(
        select(PantryItem).where(
            PantryItem.owner_id == g.current_user.id,
            func.lower(PantryItem.name) == data.name.casefold(),
            func.lower(PantryItem.unit) == data.unit.casefold(),
        )
    )
    if existing is not None:
        existing.quantity += data.quantity
        db.commit()
        db.refresh(existing)
        return jsonify(PantryItemRead.model_validate(existing).model_dump()), 200

    item = PantryItem(owner_id=g.current_user.id, **data.model_dump())
    db.add(item)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return error("Could not save this pantry item.", 409)
    db.refresh(item)
    return jsonify(PantryItemRead.model_validate(item).model_dump()), 201


@api.put("/pantry/<int:item_id>")
@authenticated
def update_pantry_item(item_id: int):
    data = validate(PantryItemInput)
    if isinstance(data, tuple):
        return data
    db = get_db()
    item = db.scalar(
        select(PantryItem).where(
            PantryItem.id == item_id,
            PantryItem.owner_id == g.current_user.id,
        )
    )
    if item is None:
        return error("Pantry item not found.", 404)
    duplicate = db.scalar(
        select(PantryItem.id).where(
            PantryItem.owner_id == g.current_user.id,
            PantryItem.id != item_id,
            func.lower(PantryItem.name) == data.name.casefold(),
            func.lower(PantryItem.unit) == data.unit.casefold(),
        )
    )
    if duplicate is not None:
        return error("An item with that name and unit already exists.", 409)
    for key, value in data.model_dump().items():
        setattr(item, key, value)
    db.commit()
    db.refresh(item)
    return jsonify(PantryItemRead.model_validate(item).model_dump())


@api.delete("/pantry/<int:item_id>")
@authenticated
def delete_pantry_item(item_id: int):
    db = get_db()
    item = db.scalar(
        select(PantryItem).where(
            PantryItem.id == item_id,
            PantryItem.owner_id == g.current_user.id,
        )
    )
    if item is None:
        return error("Pantry item not found.", 404)
    db.delete(item)
    db.commit()
    return "", 204


@api.get("/recipes")
@authenticated
def list_recipes():
    db = get_db()
    pantry = db.scalars(select(PantryItem).where(PantryItem.owner_id == g.current_user.id)).all()
    stock: dict[tuple[str, str], float] = {}
    for item in pantry:
        key = (item.name.casefold(), item.unit.casefold())
        stock[key] = stock.get(key, 0) + item.quantity
    recipes = db.scalars(
        select(Recipe)
        .options(selectinload(Recipe.ingredients))
        .where(Recipe.owner_id == g.current_user.id)
        .order_by(Recipe.name)
    )
    return jsonify([recipe_json(recipe, stock) for recipe in recipes])


@api.post("/recipes")
@authenticated
def add_recipe():
    data = validate(RecipeInput)
    if isinstance(data, tuple):
        return data
    recipe = Recipe(
        owner_id=g.current_user.id,
        name=data.name,
        instructions=data.instructions,
        ingredients=[RecipeIngredient(**item.model_dump()) for item in data.ingredients],
    )
    db = get_db()
    db.add(recipe)
    db.commit()
    db.refresh(recipe)
    return jsonify(recipe_json(recipe)), 201


@api.put("/recipes/<int:recipe_id>")
@authenticated
def update_recipe(recipe_id: int):
    data = validate(RecipeInput)
    if isinstance(data, tuple):
        return data
    db = get_db()
    recipe = db.scalar(
        select(Recipe)
        .options(selectinload(Recipe.ingredients))
        .where(Recipe.id == recipe_id, Recipe.owner_id == g.current_user.id)
    )
    if recipe is None:
        return error("Recipe not found.", 404)
    recipe.name = data.name
    recipe.instructions = data.instructions
    recipe.ingredients = [RecipeIngredient(**item.model_dump()) for item in data.ingredients]
    db.commit()
    db.refresh(recipe)
    return jsonify(recipe_json(recipe)), 200


@api.delete("/recipes/<int:recipe_id>")
@authenticated
def delete_recipe(recipe_id: int):
    db = get_db()
    recipe = db.scalar(
        select(Recipe).where(Recipe.id == recipe_id, Recipe.owner_id == g.current_user.id)
    )
    if recipe is None:
        return error("Recipe not found.", 404)
    db.delete(recipe)
    db.commit()
    return "", 204
