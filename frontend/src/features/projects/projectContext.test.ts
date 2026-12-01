import { describe, expect, it } from "vitest";
import { clearProjectContext, loadProjectContext, saveProjectContext } from "./projectContext";

describe("project context", () => {
  it("stores and restores a selected company and project", () => {
    const values = new Map<string, string>();
    const storage = { getItem: (key: string) => values.get(key) ?? null, setItem: (key: string, value: string) => values.set(key, value) };
    saveProjectContext({ companyId: "cmp_1", projectId: "prj_1" }, storage);
    expect(loadProjectContext(storage)).toEqual({ companyId: "cmp_1", projectId: "prj_1" });
  });

  it("clears a project selection when the company context changes", () => {
    const values = new Map<string, string>();
    const storage = {
      getItem: (key: string) => values.get(key) ?? null,
      setItem: (key: string, value: string) => values.set(key, value),
      removeItem: (key: string) => values.delete(key),
    };

    saveProjectContext({ companyId: "cmp_1", projectId: "prj_1" }, storage);
    clearProjectContext(storage);

    expect(loadProjectContext(storage)).toBeUndefined();
  });
});
