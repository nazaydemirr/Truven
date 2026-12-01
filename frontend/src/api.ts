/** Uses Vite's same-origin proxy locally and an optional API origin after deployment. */
const apiOrigin = import.meta.env.VITE_API_ORIGIN ?? "";

export function apiPath(path: string): string {
  return `${apiOrigin}/api${path}`;
}
