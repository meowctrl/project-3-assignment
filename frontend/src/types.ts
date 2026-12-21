export interface User {
  id: number;
  email: string;
}

export interface AuthResponse {
  user: User;
}

export interface PantryItem {
  id: number;
  name: string;
  quantity: number;
  unit: string;
}

export interface Ingredient {
  id?: number;
  name: string;
  quantity: number;
  unit: string;
}

export interface Recipe {
  id: number;
  name: string;
  instructions: string;
  ingredients: Ingredient[];
  matches: number;
  missing: string[];
}

export type RecipeInput = Pick<Recipe, "name" | "instructions"> & {
  ingredients: Omit<Ingredient, "id">[];
};
