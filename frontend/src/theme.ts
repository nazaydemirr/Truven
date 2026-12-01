export type Theme = "light" | "dark";

export const THEME_STORAGE_KEY = "truven.theme";

export function resolveTheme(preference: string | null, prefersDark: boolean): Theme {
  if (preference === "light" || preference === "dark") return preference;
  return prefersDark ? "dark" : "light";
}

export function loadThemePreference(): Theme | undefined {
  if (typeof window === "undefined") return undefined;
  try {
    const value = window.localStorage.getItem(THEME_STORAGE_KEY);
    return value === "light" || value === "dark" ? value : undefined;
  } catch {
    return undefined;
  }
}

export function applyTheme(theme: Theme): Theme {
  if (typeof document !== "undefined") document.documentElement.dataset.theme = theme;
  return theme;
}

export function initializeTheme(): Theme {
  const preference = loadThemePreference();
  const prefersDark = typeof window !== "undefined" && typeof window.matchMedia === "function"
    ? window.matchMedia("(prefers-color-scheme: dark)").matches
    : false;
  return applyTheme(resolveTheme(preference ?? null, prefersDark));
}

export function saveThemePreference(theme: Theme): void {
  applyTheme(theme);
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(THEME_STORAGE_KEY, theme);
  } catch {
    // The current session still uses the selected theme when storage is unavailable.
  }
}
