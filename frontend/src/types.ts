export interface User {
  id: number;
  email: string;
}

export interface AuthResponse {
  access_token: string;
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
