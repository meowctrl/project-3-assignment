import { useEffect, useState, type FormEvent } from "react";
import { api, ApiError } from "./api";
import type { PantryItem, Recipe, RecipeInput, User } from "./types";

type Page = "pantry" | "recipes";

function errorText(error: unknown): string {
  return error instanceof Error ? error.message : "Something went wrong. Please try again.";
}

export default function App() {
  const [user, setUser] = useState<User | null>(null);
  const [starting, setStarting] = useState(true);
  const [startupError, setStartupError] = useState("");
  const [page, setPage] = useState<Page>("pantry");
  const [pantry, setPantry] = useState<PantryItem[]>([]);
  const [recipes, setRecipes] = useState<Recipe[]>([]);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  function clearSession(message = "") {
    setUser(null);
    setPantry([]);
    setRecipes([]);
    setError("");
    setMessage("");
    setStartupError(message);
  }

  useEffect(() => {
    api.me()
      .then(setUser)
      .catch((loadError: unknown) => {
        setUser(null);
        if (!(loadError instanceof ApiError) || loadError.status !== 401) {
          setStartupError(errorText(loadError));
        }
      })
      .finally(() => setStarting(false));
  }, []);

  useEffect(() => {
    if (!user) return;
    Promise.all([api.pantry(), api.recipes()])
      .then(([items, meals]) => {
        setPantry(items);
        setRecipes(meals);
      })
      .catch((loadError: unknown) => {
        if (loadError instanceof ApiError && loadError.status === 401) {
          clearSession("Your session expired. Please sign in again.");
        } else {
          setError(errorText(loadError));
        }
      });
  }, [user]);

  async function save(action: () => Promise<unknown>, success: string): Promise<boolean> {
    setError("");
    setMessage("");
    try {
      await action();
      const [items, meals] = await Promise.all([api.pantry(), api.recipes()]);
      setPantry(items);
      setRecipes(meals);
      setMessage(success);
      return true;
    } catch (actionError) {
      if (actionError instanceof ApiError && actionError.status === 401) {
        clearSession("Your session expired. Please sign in again.");
        return false;
      }
      setError(errorText(actionError));
      return false;
    }
  }

  async function signOut() {
    setError("");
    try {
      await api.logout();
    } catch (logoutError) {
      if (logoutError instanceof ApiError && logoutError.status === 401) {
        clearSession("Your session expired. Please sign in again.");
        return;
      }
      setError(errorText(logoutError));
      return;
    }
    clearSession();
  }

  if (starting) return <main className="loading">Loading your kitchen…</main>;
  if (!user) return <AuthPage onLogin={(account) => { setStartupError(""); setUser(account); }} initialError={startupError} />;

  return (
    <main className="app">
      <header className="header">
        <a className="logo" href="#" onClick={(event) => { event.preventDefault(); setPage("pantry"); }}>Pantry <span>to</span> Plate</a>
        <div className="account"><span>{user.email}</span><button className="link-button" onClick={signOut}>Sign out</button></div>
      </header>

      <nav className="tabs" aria-label="Your resources">
        <button className={page === "pantry" ? "selected" : ""} onClick={() => setPage("pantry")}>My pantry <span>{pantry.length}</span></button>
        <button className={page === "recipes" ? "selected" : ""} onClick={() => setPage("recipes")}>My recipes <span>{recipes.length}</span></button>
      </nav>

      <section className="content">
        <div className="intro">
          <p className="kicker">YOUR KITCHEN</p>
          <h1>{page === "pantry" ? "What’s in your pantry?" : "Meals from your ingredients."}</h1>
          <p>{page === "pantry"
            ? "Add ingredients you have. Your pantry is private to your account."
            : "Add a recipe and see which ingredients you already have."}</p>
        </div>
        {error && <div className="notice error" role="alert">{error}</div>}
        {message && <div className="notice success" role="status">{message}</div>}

        {page === "pantry"
          ? <PantryPage
              items={pantry}
              onAdd={(item) => save(() => api.addPantryItem(item), "Ingredient added.")}
              onUpdate={(id, item) => save(() => api.updatePantryItem(id, item), "Ingredient updated.")}
              onDelete={(id) => save(() => api.deletePantryItem(id), "Ingredient removed.")}
            />
          : <RecipesPage
              recipes={recipes}
              onAdd={(recipe) => save(() => api.addRecipe(recipe), "Recipe added.")}
              onUpdate={(id, recipe) => save(() => api.updateRecipe(id, recipe), "Recipe updated.")}
              onDelete={(id) => save(() => api.deleteRecipe(id), "Recipe removed.")}
            />}
      </section>
      <footer>Your pantry and recipes are visible only to you.</footer>
    </main>
  );
}

function AuthPage({ onLogin, initialError }: { onLogin: (user: User) => void; initialError: string }) {
  const [mode, setMode] = useState<"signup" | "login">("signup");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState(initialError);
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const result = mode === "signup"
        ? await api.signup(email, password)
        : await api.login(email, password);
      onLogin(result.user);
    } catch (authError) {
      setError(errorText(authError));
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="auth-page">
      <section className="auth-card">
        <p className="kicker">PANTRY TO PLATE</p>
        <h1>{mode === "signup" ? "Cook with what you have." : "Welcome back."}</h1>
        <p className="auth-copy">Create an account to save your pantry and recipes.</p>
        <form onSubmit={submit}>
          <label htmlFor="email">Email</label>
          <input id="email" type="email" autoComplete="email" required value={email} onChange={(event) => setEmail(event.target.value)} />
          <label htmlFor="password">Password <span>(at least 8 characters)</span></label>
          <input id="password" type="password" autoComplete={mode === "signup" ? "new-password" : "current-password"} minLength={8} maxLength={128} required value={password} onChange={(event) => setPassword(event.target.value)} />
          {error && <p className="form-error" role="alert">{error}</p>}
          <button className="primary-button" disabled={busy}>{busy ? "Please wait…" : mode === "signup" ? "Create account" : "Sign in"}</button>
        </form>
        <p className="switch-auth">
          {mode === "signup" ? "Already have an account?" : "Need an account?"}{" "}
          <button className="link-button" onClick={() => { setError(""); setMode(mode === "signup" ? "login" : "signup"); }}>
            {mode === "signup" ? "Sign in" : "Sign up"}
          </button>
        </p>
      </section>
    </main>
  );
}

function PantryPage({ items, onAdd, onUpdate, onDelete }: {
  items: PantryItem[];
  onAdd: (item: Omit<PantryItem, "id">) => Promise<boolean>;
  onUpdate: (id: number, item: Omit<PantryItem, "id">) => Promise<boolean>;
  onDelete: (id: number) => Promise<boolean>;
}) {
  const [name, setName] = useState("");
  const [quantity, setQuantity] = useState("1");
  const [unit, setUnit] = useState("");

  async function submit(event: FormEvent) {
    event.preventDefault();
    const added = await onAdd({ name: name.trim(), quantity: Number(quantity), unit: unit.trim() });
    if (added) {
      setName("");
      setQuantity("1");
      setUnit("");
    }
  }

  return (
    <div className="columns">
      <form className="panel form-panel" onSubmit={submit}>
        <h2>Add an ingredient</h2>
        <label htmlFor="ingredient">Name</label>
        <input id="ingredient" value={name} onChange={(event) => setName(event.target.value)} placeholder="e.g. rice" maxLength={100} required />
        <div className="form-row">
          <div><label htmlFor="amount">Amount</label><input id="amount" type="number" step="any" min="0.01" value={quantity} onChange={(event) => setQuantity(event.target.value)} required /></div>
          <div><label htmlFor="unit">Unit (optional)</label><input id="unit" value={unit} onChange={(event) => setUnit(event.target.value)} placeholder="e.g. cup" maxLength={40} /></div>
        </div>
        <button className="primary-button">Add to pantry</button>
      </form>
      <section className="panel list-panel">
        <h2>Your ingredients <span className="subtle-count">{items.length}</span></h2>
        {items.length === 0
          ? <p className="empty">Your pantry is empty. Add an ingredient to get started.</p>
          : <ul>{items.map((item) => <PantryItemRow key={item.id} item={item} onUpdate={onUpdate} onDelete={onDelete} />)}</ul>}
      </section>
    </div>
  );
}

function PantryItemRow({ item, onUpdate, onDelete }: {
  item: PantryItem;
  onUpdate: (id: number, item: Omit<PantryItem, "id">) => Promise<boolean>;
  onDelete: (id: number) => Promise<boolean>;
}) {
  const [editing, setEditing] = useState(false);
  const [name, setName] = useState(item.name);
  const [quantity, setQuantity] = useState(String(item.quantity));
  const [unit, setUnit] = useState(item.unit);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (await onUpdate(item.id, { name: name.trim(), quantity: Number(quantity), unit: unit.trim() })) {
      setEditing(false);
    }
  }

  return (
    <li className="pantry-row">
      <div className="pantry-item">
        <span><strong>{item.name}</strong><small>{item.quantity} {item.unit}</small></span>
        {editing && <form className="inline-edit" onSubmit={submit}>
          <label htmlFor={`edit-name-${item.id}`}>Name</label>
          <input id={`edit-name-${item.id}`} value={name} onChange={(event) => setName(event.target.value)} maxLength={100} required />
          <div className="form-row">
            <div><label htmlFor={`edit-quantity-${item.id}`}>Amount</label><input id={`edit-quantity-${item.id}`} type="number" step="any" min="0.01" value={quantity} onChange={(event) => setQuantity(event.target.value)} required /></div>
            <div><label htmlFor={`edit-unit-${item.id}`}>Unit</label><input id={`edit-unit-${item.id}`} value={unit} onChange={(event) => setUnit(event.target.value)} maxLength={40} /></div>
          </div>
          <div className="row-actions">
            <button className="primary-button" type="submit">Save</button>
            <button className="delete-button" type="button" onClick={() => setEditing(false)}>Cancel</button>
          </div>
        </form>}
      </div>
      {!editing && <div className="row-actions">
        <button className="delete-button" onClick={() => setEditing(true)} aria-label={`Edit ${item.name}`}>Edit</button>
        <button className="delete-button" onClick={() => onDelete(item.id)} aria-label={`Remove ${item.name}`}>Remove</button>
      </div>}
    </li>
  );
}

function RecipesPage({ recipes, onAdd, onUpdate, onDelete }: {
  recipes: Recipe[];
  onAdd: (recipe: RecipeInput) => Promise<boolean>;
  onUpdate: (id: number, recipe: RecipeInput) => Promise<boolean>;
  onDelete: (id: number) => Promise<boolean>;
}) {
  const [name, setName] = useState("");
  const [ingredientNames, setIngredientNames] = useState("");
  const [instructions, setInstructions] = useState("");
  const [editingId, setEditingId] = useState<number | null>(null);

  function startEditing(recipe: Recipe) {
    setEditingId(recipe.id);
    setName(recipe.name);
    setInstructions(recipe.instructions);
    setIngredientNames(recipe.ingredients.map((ingredient) => ingredient.name).join(", "));
  }

  function cancelEditing() {
    setEditingId(null);
    setName("");
    setIngredientNames("");
    setInstructions("");
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    const ingredients = ingredientNames.split(",").map((value) => value.trim()).filter(Boolean);
    if (!ingredients.length) return;
    const recipe = {
      name: name.trim(),
      instructions: instructions.trim(),
      ingredients: ingredients.map((ingredient) => ({ name: ingredient, quantity: 1, unit: "" })),
    };
    const saved = editingId === null
      ? await onAdd(recipe)
      : await onUpdate(editingId, recipe);
    if (saved) cancelEditing();
  }

  return (
    <div className="columns">
      <form className="panel form-panel" onSubmit={submit}>
        <h2>{editingId === null ? "Add a recipe" : "Edit recipe"}</h2>
        <label htmlFor="recipe-name">Name</label>
        <input id="recipe-name" value={name} onChange={(event) => setName(event.target.value)} placeholder="e.g. Vegetable rice" maxLength={120} required />
        <label htmlFor="recipe-ingredients">Ingredients</label>
        <input id="recipe-ingredients" value={ingredientNames} onChange={(event) => setIngredientNames(event.target.value)} placeholder="rice, beans, tomato" required />
        <label htmlFor="instructions">Instructions (optional)</label>
        <textarea id="instructions" value={instructions} onChange={(event) => setInstructions(event.target.value)} rows={3} maxLength={4000} />
        <div className="row-actions recipe-form-actions">
          <button className="primary-button">{editingId === null ? "Save recipe" : "Update recipe"}</button>
          {editingId !== null && <button className="delete-button" type="button" onClick={cancelEditing}>Cancel</button>}
        </div>
        <p className="help-text">Separate ingredients with commas. Each recipe ingredient counts as one unit.</p>
      </form>
      <section className="panel list-panel">
        <h2>Your recipes <span className="subtle-count">{recipes.length}</span></h2>
        {recipes.length === 0
          ? <p className="empty">No recipes yet. Add one to get meal matches from your pantry.</p>
          : <ul className="recipe-list">{recipes.map((recipe) => <li className="recipe" key={recipe.id}>
              <div className="recipe-title">
                <strong>{recipe.name}</strong>
                <span className={recipe.missing.length ? "match missing" : "match ready"}>
                  {recipe.missing.length ? `${recipe.matches}/${recipe.ingredients.length} ingredients` : "Ready to make"}
                </span>
              </div>
              <p className="ingredient-text">{recipe.ingredients.map((item) => item.name).join(", ")}</p>
              {recipe.missing.length > 0 && <p className="missing-text">Still need: {recipe.missing.join(", ")}</p>}
              {recipe.instructions && <p className="instructions">{recipe.instructions}</p>}
              <div className="row-actions recipe-actions">
                <button className="link-button" onClick={() => startEditing(recipe)} aria-label={`Edit ${recipe.name}`}>Edit</button>
                <button className="delete-button" onClick={() => onDelete(recipe.id)} aria-label={`Remove ${recipe.name}`}>Remove</button>
              </div>
            </li>)}</ul>}
      </section>
    </div>
  );
}
