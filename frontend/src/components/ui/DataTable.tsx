import type { ReactNode } from "react";
export function DataTable({ headers, children }: { headers: string[]; children: ReactNode }) {
  return <div className="ui-table-scroll"><table className="ui-table"><thead><tr>{headers.map(header => <th key={header} scope="col">{header}</th>)}</tr></thead><tbody>{children}</tbody></table></div>;
}
