import { useState } from "react";
import { apiRequest } from "../api.js";

const CATEGORY_BADGES = {
  Groceries: "bg-emerald-50 text-emerald-800 border-emerald-200/70",
  Leisure: "bg-amber-50 text-amber-800 border-amber-200/70",
  Electronics: "bg-sky-50 text-sky-800 border-sky-200/70",
  Utilities: "bg-stone-100 text-stone-700 border-stone-200",
  Clothing: "bg-rose-50 text-rose-800 border-rose-200/70",
  Health: "bg-teal-50 text-teal-800 border-teal-200/70",
  Others: "bg-zinc-100 text-zinc-700 border-zinc-200",
};

export default function ExpenseTable({
  expenses,
  loading,
  isFiltered = false,
  editingId = null,
  onEditExpense,
  onExpenseDeleted,
  onUnauthorized,
}) {
  const [confirmId, setConfirmId] = useState(null);
  const [deletingId, setDeletingId] = useState(null);
  const [error, setError] = useState("");

  async function handleConfirmDelete(expenseId) {
    setError("");
    setDeletingId(expenseId);

    try {
      await apiRequest(`/expenses/${expenseId}`, {
        method: "DELETE",
      });

      setConfirmId(null);
      if (onExpenseDeleted) {
        onExpenseDeleted(expenseId);
      }
    } catch (err) {
      if (err.status === 401 && onUnauthorized) {
        onUnauthorized();
        return;
      }
      setError(err.message);
    } finally {
      setDeletingId(null);
    }
  }

  function renderActions(expense) {
    const isDeleting = deletingId === expense.id;
    const isConfirming = confirmId === expense.id;
    const isBeingEdited = editingId === expense.id;

    if (isConfirming) {
      return (
        <div className="inline-flex items-center gap-1.5">
          <button
            type="button"
            onClick={() => handleConfirmDelete(expense.id)}
            disabled={isDeleting}
            className="text-xs font-medium text-white bg-red-600 hover:bg-red-700 disabled:opacity-50 px-2.5 py-1 rounded-md transition-colors cursor-pointer"
          >
            {isDeleting ? "Deleting..." : "Confirm"}
          </button>
          <button
            type="button"
            onClick={() => setConfirmId(null)}
            disabled={isDeleting}
            className="text-xs font-medium text-stone-600 hover:text-stone-900 hover:bg-stone-100 px-2 py-1 rounded-md transition-colors cursor-pointer"
          >
            Cancel
          </button>
        </div>
      );
    }

    return (
      <div className="inline-flex items-center gap-1">
        <button
          type="button"
          onClick={() => {
            setConfirmId(null);
            if (onEditExpense) {
              onEditExpense(expense);
            }
          }}
          disabled={isBeingEdited}
          className="text-xs font-medium text-stone-600 hover:text-emerald-800 hover:bg-emerald-50 disabled:opacity-50 px-2.5 py-1.5 rounded-md transition-colors duration-150 cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-600"
        >
          {isBeingEdited ? "Editing" : "Edit"}
        </button>
        <button
          type="button"
          onClick={() => setConfirmId(expense.id)}
          className="text-xs font-medium text-stone-500 hover:text-red-700 hover:bg-red-50 px-2.5 py-1.5 rounded-md transition-colors duration-150 cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-red-500"
        >
          Delete
        </button>
      </div>
    );
  }

  if (loading) {
    return (
      <div className="bg-white border border-stone-200/80 rounded-xl shadow-xs p-5 space-y-3">
        <div className="h-4 w-32 bg-stone-100 rounded animate-pulse" />
        <div className="h-10 w-full bg-stone-100 rounded animate-pulse" />
        <div className="h-10 w-full bg-stone-100 rounded animate-pulse" />
        <div className="h-10 w-full bg-stone-100 rounded animate-pulse" />
      </div>
    );
  }

  if (!expenses.length) {
    return (
      <div className="bg-white border border-stone-200/80 rounded-xl shadow-xs py-14 px-6 text-center">
        <h3 className="text-sm font-semibold text-stone-900">
          {isFiltered ? "No matching expenses" : "No expenses recorded yet"}
        </h3>
        <p className="mt-1 text-sm text-stone-500 max-w-sm mx-auto">
          {isFiltered
            ? "Try widening your time range, clearing search text, or switching category."
            : "Add your first expense above to start tracking your spending."}
        </p>
      </div>
    );
  }

  return (
    <div className="bg-white border border-stone-200/80 rounded-xl shadow-xs overflow-hidden">
      <div className="px-5 py-3.5 border-b border-stone-200/80 flex items-center justify-between">
        <h2 className="text-sm font-semibold tracking-tight text-stone-900">
          Ledger
        </h2>
        <span className="text-xs text-stone-500 tabular-nums">
          {expenses.length} {expenses.length === 1 ? "item" : "items"}
        </span>
      </div>

      {error && (
        <div
          role="alert"
          className="mx-5 mt-3 rounded-lg border border-red-200 bg-red-50 px-3.5 py-2 text-sm text-red-700"
        >
          {error}
        </div>
      )}

      {/* Mobile card list */}
      <div className="sm:hidden divide-y divide-stone-100">
        {expenses.map((expense) => {
          const badgeStyle =
            CATEGORY_BADGES[expense.category] || CATEGORY_BADGES.Others;
          return (
            <div key={expense.id} className="p-4 space-y-2.5">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <p className="text-sm font-medium text-stone-900">
                    {expense.title}
                  </p>
                  <p className="text-xs text-stone-500 tabular-nums mt-0.5">
                    {expense.expense_date}
                  </p>
                </div>
                <span className="text-sm font-semibold text-stone-900 tabular-nums whitespace-nowrap">
                  ${Number(expense.amount).toFixed(2)}
                </span>
              </div>
              <div className="flex items-center justify-between gap-2">
                <span
                  className={`inline-flex items-center px-2 py-0.5 rounded-md border text-xs font-medium ${badgeStyle}`}
                >
                  {expense.category}
                </span>
                {renderActions(expense)}
              </div>
            </div>
          );
        })}
      </div>

      {/* Desktop table */}
      <div className="hidden sm:block overflow-x-auto">
        <table className="w-full text-left border-collapse">
          <thead>
            <tr className="bg-stone-50/80 border-b border-stone-200/80">
              <th className="py-2.5 px-5 text-[11px] font-semibold uppercase tracking-wider text-stone-500">
                Date
              </th>
              <th className="py-2.5 px-4 text-[11px] font-semibold uppercase tracking-wider text-stone-500">
                Title
              </th>
              <th className="py-2.5 px-4 text-[11px] font-semibold uppercase tracking-wider text-stone-500">
                Category
              </th>
              <th className="py-2.5 px-4 text-[11px] font-semibold uppercase tracking-wider text-stone-500 text-right">
                Amount
              </th>
              <th className="py-2.5 px-5 text-[11px] font-semibold uppercase tracking-wider text-stone-500 text-right">
                Actions
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-stone-100">
            {expenses.map((expense) => {
              const badgeStyle =
                CATEGORY_BADGES[expense.category] || CATEGORY_BADGES.Others;
              const isBeingEdited = editingId === expense.id;
              return (
                <tr
                  key={expense.id}
                  className={`transition-colors duration-100 ${
                    isBeingEdited ? "bg-emerald-50/40" : "hover:bg-stone-50/80"
                  }`}
                >
                  <td className="py-3 px-5 text-sm text-stone-500 tabular-nums whitespace-nowrap">
                    {expense.expense_date}
                  </td>
                  <td className="py-3 px-4 text-sm font-medium text-stone-900">
                    {expense.title}
                  </td>
                  <td className="py-3 px-4 whitespace-nowrap">
                    <span
                      className={`inline-flex items-center px-2 py-0.5 rounded-md border text-xs font-medium ${badgeStyle}`}
                    >
                      {expense.category}
                    </span>
                  </td>
                  <td className="py-3 px-4 text-sm font-semibold text-stone-900 tabular-nums text-right whitespace-nowrap">
                    ${Number(expense.amount).toFixed(2)}
                  </td>
                  <td className="py-3 px-5 text-right whitespace-nowrap">
                    {renderActions(expense)}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
