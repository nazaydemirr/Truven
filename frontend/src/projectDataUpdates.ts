export type ProjectDataSection = "insights" | "reviews";

export type ProjectDataUpdate = {
  workspaceId: string;
  projectId: string;
  section: ProjectDataSection;
  data: unknown[];
};

type ProjectDataListener = (update: ProjectDataUpdate) => void;

const listeners = new Set<ProjectDataListener>();

export function publishProjectDataUpdate(update: ProjectDataUpdate) {
  listeners.forEach((listener) => listener(update));
}

export function subscribeProjectDataUpdates(listener: ProjectDataListener) {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}
