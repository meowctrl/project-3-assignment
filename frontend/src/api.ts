import type { AuthResponse, PantryItem, Recipe, User } from "./types";

const API_URL = import.meta.env.VITE_API_URL ?? "";

export class ApiError extends Error {
  constructor(message: string, readonly status: number) {
    super(message);
    this.name = "ApiError";
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers);
  if (options.body) headers.set("Content-Type", "application/json");
  if (options.method && !["GET", "HEAD", "OPTIONS"].includes(options.method.toUpperCase())) {
    headers.set("X-Requested-With", "XMLHttpRequest");
  }

  const response = await fetch(`${API_URL}/api${path}`, {
    ...options,
    credentials: "include",
    headers,
  });
  if (!response.ok) {
    const body = (await response.json().catch(() => null)) as { detail?: string } | null;
    throw new ApiError(body?.detail ?? `Request failed (${response.status}).`, response.status);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

export const api = {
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
  logout: () => request<void>("/auth/logout", { method: "POST" }),
  me: () => request<User>("/auth/me"),
  pantry: () => request<PantryItem[]>("/pantry"),
  addPantryItem: (item: Omit<PantryItem, "id">) =>
    request<PantryItem>("/pantry", { method: "POST", body: JSON.stringify(item) }),
  updatePantryItem: (id: number, item: Omit<PantryItem, "id">) =>
    request<PantryItem>(`/pantry/${id}`, { method: "PUT", body: JSON.stringify(item) }),
  deletePantryItem: (id: number) =>
    request<void>(`/pantry/${id}`, { method: "DELETE" }),
  recipes: () => request<Recipe[]>("/recipes"),
  addRecipe: (recipe: { name: string; instructions: string; ingredients: Omit<Recipe["ingredients"][number], "id">[] }) =>
    request<Recipe>("/recipes", { method: "POST", body: JSON.stringify(recipe) }),
  updateRecipe: (id: number, recipe: { name: string; instructions: string; ingredients: Omit<Recipe["ingredients"][number], "id">[] }) =>
    request<Recipe>(`/recipes/${id}`, { method: "PUT", body: JSON.stringify(recipe) }),
  deleteRecipe: (id: number) =>
    request<void>(`/recipes/${id}`, { method: "DELETE" }),
};
