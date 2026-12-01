export type StoredProjectContext = { companyId: string; projectId: string };

const key = "truven.selected-project";

export function loadProjectContext(storage: Pick<Storage, "getItem"> = window.localStorage): StoredProjectContext | undefined {
  try {
    const raw = storage.getItem(key);
    if (!raw) return undefined;
    const value = JSON.parse(raw) as Partial<StoredProjectContext>;
    return typeof value.companyId === "string" && typeof value.projectId === "string" ? { companyId: value.companyId, projectId: value.projectId } : undefined;
  } catch { return undefined; }
}

export function saveProjectContext(context: StoredProjectContext, storage: Pick<Storage, "setItem"> = window.localStorage): void {
  storage.setItem(key, JSON.stringify(context));
}

export function clearProjectContext(storage: Pick<Storage, "removeItem"> = window.localStorage): void {
  storage.removeItem(key);
}
