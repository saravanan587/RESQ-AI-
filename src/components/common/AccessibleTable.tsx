import type { ReactNode } from "react";

interface Column<T> {
  key: string;
  header: string;
  render: (row: T) => ReactNode;
}

interface AccessibleTableProps<T> {
  caption: string;
  columns: Column<T>[];
  rows: T[];
  rowKey: (row: T, index: number) => string;
  emptyMessage?: string;
}

export function AccessibleTable<T>({
  caption,
  columns,
  rows,
  rowKey,
  emptyMessage = "No records available.",
}: AccessibleTableProps<T>) {
  if (rows.length === 0) {
    return (
      <div className="rounded-xl border border-navy-700 bg-navy-900 p-6 text-center text-sm text-slate-400">
        {emptyMessage}
      </div>
    );
  }

  return (
    <div className="overflow-x-auto rounded-xl border border-navy-700 bg-navy-900">
      <table className="min-w-full divide-y divide-navy-700 text-left text-sm">
        <caption className="sr-only">{caption}</caption>
        <thead className="bg-navy-800/80 text-xs font-semibold uppercase tracking-wider text-slate-300">
          <tr>
            {columns.map((col) => (
              <th key={col.key} scope="col" className="px-4 py-3">
                {col.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-navy-800 text-slate-200">
          {rows.map((row, idx) => (
            <tr key={rowKey(row, idx)} className="hover:bg-navy-800/50">
              {columns.map((col) => (
                <td key={col.key} className="whitespace-nowrap px-4 py-3">
                  {col.render(row)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
