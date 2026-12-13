import type { AuthResponse, PantryItem, Recipe, User } from "./types";

const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";
const TOKEN_KEY = "pantry-token";

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers);
  headers.set("Content-Type", "application/json");
  const token = localStorage.getItem(TOKEN_KEY);
  if (token) headers.set("Authorization", `Bearer ${token}`);

  const response = await fetch(`${API_URL}/api${path}`, { ...options, headers });
  if (!response.ok) {
    const body = (await response.json().catch(() => null)) as { detail?: string } | null;
    throw new Error(body?.detail ?? `Request failed (${response.status}).`);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

export const api = {
  tokenKey: TOKEN_KEY,
  signup: (email: string, password: string) =>
    request<AuthResponse>("/auth/signup", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  login: (email: string, password: string) =>
    request<AuthResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  me: () => request<User>("/auth/me"),
  pantry: () => request<PantryItem[]>("/pantry"),
  addPantryItem: (item: Omit<PantryItem, "id">) =>
    request<PantryItem>("/pantry", { method: "POST", body: JSON.stringify(item) }),
  deletePantryItem: (id: number) =>
    request<void>(`/pantry/${id}`, { method: "DELETE" }),
  recipes: () => request<Recipe[]>("/recipes"),
  addRecipe: (recipe: { name: string; instructions: string; ingredients: Omit<Recipe["ingredients"][number], "id">[] }) =>
    request<Recipe>("/recipes", { method: "POST", body: JSON.stringify(recipe) }),
  deleteRecipe: (id: number) =>
    request<void>(`/recipes/${id}`, { method: "DELETE" }),
};
