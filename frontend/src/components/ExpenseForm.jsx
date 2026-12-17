import { useState } from "react";
import { apiRequest } from "../api.js";
import { CATEGORIES } from "../constants.js";

function getTodayDate() {
  const now = new Date();
  const year = now.getFullYear();
  const month = String(now.getMonth() + 1).padStart(2, "0");
  const day = String(now.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

const INPUT_CLASS =
  "w-full rounded-lg border border-stone-300 bg-white px-3 py-2 text-sm text-stone-900 placeholder:text-stone-400 transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-600 focus-visible:border-emerald-600";

const LABEL_CLASS =
  "block text-[11px] font-semibold uppercase tracking-wider text-stone-500 mb-1.5";

export default function ExpenseForm({
  editingExpense = null,
  onExpenseCreated,
  onExpenseUpdated,
  onCancelEdit,
  onUnauthorized,
}) {
  const isEditing = Boolean(editingExpense);
  const [title, setTitle] = useState(editingExpense?.title ?? "");
  const [amount, setAmount] = useState(
    editingExpense ? String(editingExpense.amount) : "",
  );
  const [category, setCategory] = useState(
    editingExpense?.category ?? "Groceries",
  );
  const [expenseDate, setExpenseDate] = useState(
    editingExpense?.expense_date ?? getTodayDate(),
  );
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    setSubmitting(true);

    try {
      const numericAmount = Number(amount);
      const payload = {
        title: title.trim(),
        amount: numericAmount,
        category,
        expense_date: expenseDate,
      };

      if (isEditing) {
        const data = await apiRequest(`/expenses/${editingExpense.id}`, {
          method: "PUT",
          body: payload,
        });
        if (onExpenseUpdated) {
          onExpenseUpdated(data.expense);
        }
      } else {
        const data = await apiRequest("/expenses", {
          method: "POST",
          body: payload,
        });
        setTitle("");
        setAmount("");
        setCategory("Groceries");
        setExpenseDate(getTodayDate());
        if (onExpenseCreated) {
          onExpenseCreated(data.expense);
        }
      }
    } catch (err) {
      if (err.status === 401 && onUnauthorized) {
        onUnauthorized();
        return;
      }
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form
      onSubmit={handleSubmit}
      className={`bg-white rounded-xl shadow-xs p-5 sm:p-6 border transition-colors ${
        isEditing
          ? "border-emerald-600/60 ring-1 ring-emerald-600/20"
          : "border-stone-200/80"
      }`}
    >
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-2.5">
          <h2 className="text-sm font-semibold tracking-tight text-stone-900">
            {isEditing ? "Edit Expense" : "Add Expense"}
          </h2>
          {isEditing && (
            <span className="text-xs font-medium text-emerald-800 bg-emerald-50 border border-emerald-200/80 px-2 py-0.5 rounded-md">
              Editing #{editingExpense.id}
            </span>
          )}
        </div>
        {isEditing ? (
          <button
            type="button"
            onClick={onCancelEdit}
            className="text-xs font-medium text-stone-500 hover:text-stone-900 px-2.5 py-1 rounded-md hover:bg-stone-100 transition-colors cursor-pointer"
          >
            Cancel edit
          </button>
        ) : (
          <span className="text-xs text-stone-400">All fields required</span>
        )}
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-12 gap-3.5 items-end">
        <div className="sm:col-span-4">
          <label htmlFor="title" className={LABEL_CLASS}>
            Title
          </label>
          <input
            id="title"
            type="text"
            placeholder="Coffee, internet bill..."
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            required
            className={INPUT_CLASS}
          />
        </div>

        <div className="sm:col-span-2">
          <label htmlFor="amount" className={LABEL_CLASS}>
            Amount
          </label>
          <input
            id="amount"
            type="number"
            step="0.01"
            min="0.01"
            placeholder="0.00"
            value={amount}
            onChange={(e) => setAmount(e.target.value)}
            required
            className={`${INPUT_CLASS} tabular-nums text-right`}
          />
        </div>

        <div className="sm:col-span-2">
          <label htmlFor="category" className={LABEL_CLASS}>
            Category
          </label>
          <select
            id="category"
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            className={INPUT_CLASS}
          >
            {CATEGORIES.map((cat) => (
              <option key={cat} value={cat}>
                {cat}
              </option>
            ))}
          </select>
        </div>

        <div className="sm:col-span-2">
          <label htmlFor="expense_date" className={LABEL_CLASS}>
            Date
          </label>
          <input
            id="expense_date"
            type="date"
            value={expenseDate}
            onChange={(e) => setExpenseDate(e.target.value)}
            required
            className={`${INPUT_CLASS} tabular-nums`}
          />
        </div>

        <div className="sm:col-span-2">
          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-lg bg-emerald-700 hover:bg-emerald-800 active:bg-emerald-900 disabled:opacity-60 disabled:cursor-not-allowed text-white text-sm font-medium px-4 py-2 transition-colors duration-150 cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-600 focus-visible:ring-offset-2"
          >
            {submitting
              ? "Saving..."
              : isEditing
                ? "Save Changes"
                : "Add Expense"}
          </button>
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="mt-3.5 rounded-lg border border-red-200 bg-red-50 px-3.5 py-2 text-sm text-red-700"
        >
          {error}
        </div>
      )}
    </form>
  );
}
