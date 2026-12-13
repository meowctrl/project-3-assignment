from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.dependencies import get_current_user
from app.models import PantryItem, Recipe, RecipeIngredient, User
from app.schemas import Credentials, PantryItemInput, PantryItemRead, RecipeInput, RecipeRead, TokenRead, UserRead
from app.security import create_access_token, hash_password, verify_password


router = APIRouter(prefix="/api")


@router.post("/auth/signup", response_model=TokenRead, status_code=status.HTTP_201_CREATED)
def signup(data: Credentials, db: Session = Depends(get_db)) -> TokenRead:
    user = User(email=data.email, password_hash=hash_password(data.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Email is already registered.") from None
    db.refresh(user)
    return TokenRead(access_token=create_access_token(user.id), user=user)


@router.post("/auth/login", response_model=TokenRead)
def login(data: Credentials, db: Session = Depends(get_db)) -> TokenRead:
    user = db.scalar(select(User).where(User.email == data.email))
    if user is None or not verify_password(data.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Email or password is incorrect.")
    return TokenRead(access_token=create_access_token(user.id), user=user)


@router.get("/auth/me", response_model=UserRead)
def me(user: User = Depends(get_current_user)) -> User:
    return user


@router.get("/pantry", response_model=list[PantryItemRead])
def list_pantry(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return list(
        db.scalars(
            select(PantryItem)
            .where(PantryItem.owner_id == user.id)
            .order_by(PantryItem.name)
        )
    )


@router.post("/pantry", response_model=PantryItemRead, status_code=status.HTTP_201_CREATED)
def add_pantry_item(
    data: PantryItemInput,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PantryItem:
    existing = db.scalar(
        select(PantryItem).where(
            PantryItem.owner_id == user.id,
            func.lower(PantryItem.name) == data.name.casefold(),
            func.lower(PantryItem.unit) == data.unit.casefold(),
        )
    )
    if existing is not None:
        existing.quantity += data.quantity
        db.commit()
        db.refresh(existing)
        return existing

    item = PantryItem(owner_id=user.id, **data.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.delete("/pantry/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_pantry_item(
    item_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    item = db.scalar(
        select(PantryItem).where(PantryItem.id == item_id, PantryItem.owner_id == user.id)
    )
    if item is None:
        raise HTTPException(status_code=404, detail="Pantry item not found.")
    db.delete(item)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/recipes", response_model=list[RecipeRead])
def list_recipes(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    pantry = db.scalars(select(PantryItem).where(PantryItem.owner_id == user.id)).all()
    stock: dict[tuple[str, str], float] = {}
    for item in pantry:
        key = (item.name.casefold(), item.unit.casefold())
        stock[key] = stock.get(key, 0) + item.quantity
    recipes = db.scalars(
        select(Recipe)
        .options(selectinload(Recipe.ingredients))
        .where(Recipe.owner_id == user.id)
        .order_by(Recipe.name)
    ).all()

    results = []
    for recipe in recipes:
        required: dict[tuple[str, str], float] = {}
        names: dict[tuple[str, str], str] = {}
        counts: dict[tuple[str, str], int] = {}
        for ingredient in recipe.ingredients:
            key = (ingredient.name.casefold(), ingredient.unit.casefold())
            required[key] = required.get(key, 0) + ingredient.quantity
            names[key] = ingredient.name
            counts[key] = counts.get(key, 0) + 1
        missing_keys = {key for key, quantity in required.items() if stock.get(key, 0) < quantity}
        missing = [names[key] for key in required if key in missing_keys]
        results.append(
            RecipeRead(
                id=recipe.id,
                name=recipe.name,
                instructions=recipe.instructions,
                ingredients=recipe.ingredients,
                matches=sum(counts[key] for key in required.keys() - missing_keys),
                missing=missing,
            )
        )
    return results


@router.post("/recipes", response_model=RecipeRead, status_code=status.HTTP_201_CREATED)
def add_recipe(
    data: RecipeInput,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RecipeRead:
    recipe = Recipe(
        owner_id=user.id,
        name=data.name,
        instructions=data.instructions,
        ingredients=[RecipeIngredient(**item.model_dump()) for item in data.ingredients],
    )
    db.add(recipe)
    db.commit()
    db.refresh(recipe)
    return RecipeRead(
        id=recipe.id,
        name=recipe.name,
        instructions=recipe.instructions,
        ingredients=recipe.ingredients,
    )


@router.delete("/recipes/{recipe_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_recipe(
    recipe_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    recipe = db.scalar(select(Recipe).where(Recipe.id == recipe_id, Recipe.owner_id == user.id))
    if recipe is None:
        raise HTTPException(status_code=404, detail="Recipe not found.")
    db.delete(recipe)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
