type Tab = { id: string; label: string; disabled?: boolean };
export function Tabs({ tabs, activeId, onChange }: { tabs: Tab[]; activeId: string; onChange: (id: string) => void }) {
  return <div className="ui-tabs" role="tablist">{tabs.map(tab => <button key={tab.id} role="tab" aria-selected={activeId === tab.id} disabled={tab.disabled} className={activeId === tab.id ? "is-selected" : ""} onClick={() => onChange(tab.id)}>{tab.label}</button>)}</div>;
}
