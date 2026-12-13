from pydantic import BaseModel, ConfigDict, Field, field_validator


def clean_name(value: str) -> str:
    value = value.strip()
    if not value:
        raise ValueError("This value cannot be empty.")
    return value


class Credentials(BaseModel):
    email: str = Field(max_length=255)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        value = value.strip().lower()
        if "@" not in value:
            raise ValueError("Enter a valid email address.")
        return value


class UserRead(BaseModel):
    id: int
    email: str

    model_config = ConfigDict(from_attributes=True)


class TokenRead(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserRead


class PantryItemInput(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    quantity: float = Field(default=1, gt=0, le=100000)
    unit: str = Field(default="", max_length=40)

    @field_validator("name", "unit")
    @classmethod
    def trim_text(cls, value: str) -> str:
        return value.strip()

    @field_validator("name")
    @classmethod
    def require_name(cls, value: str) -> str:
        return clean_name(value)


class PantryItemRead(PantryItemInput):
    id: int

    model_config = ConfigDict(from_attributes=True)


class IngredientInput(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    quantity: float = Field(default=1, gt=0, le=100000)
    unit: str = Field(default="", max_length=40)

    @field_validator("name", "unit")
    @classmethod
    def trim_text(cls, value: str) -> str:
        return value.strip()

    @field_validator("name")
    @classmethod
    def require_name(cls, value: str) -> str:
        return clean_name(value)


class IngredientRead(IngredientInput):
    id: int

    model_config = ConfigDict(from_attributes=True)


class RecipeInput(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    instructions: str = Field(default="", max_length=4000)
    ingredients: list[IngredientInput] = Field(min_length=1, max_length=50)

    @field_validator("name", "instructions")
    @classmethod
    def trim_text(cls, value: str) -> str:
        return value.strip()

    @field_validator("name")
    @classmethod
    def require_name(cls, value: str) -> str:
        return clean_name(value)


class RecipeRead(BaseModel):
    id: int
    name: str
    instructions: str
    ingredients: list[IngredientRead]
    matches: int = 0
    missing: list[str] = Field(default_factory=list)
