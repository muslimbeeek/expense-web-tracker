import { useCallback, useEffect, useState } from "react";
import { apiRequest, clearToken, getToken, getUserEmail } from "./api.js";
import AuthForm from "./components/AuthForm.jsx";
import ExpenseForm from "./components/ExpenseForm.jsx";
import ExpenseTable from "./components/ExpenseTable.jsx";
import FilterBar from "./components/FilterBar.jsx";

function buildExpensesPath(period, startDate, endDate) {
  if (period === "all") {
    return "/expenses";
  }
  if (period === "custom") {
    const params = new URLSearchParams();
    if (startDate) {
      params.set("start_date", startDate);
    }
    if (endDate) {
      params.set("end_date", endDate);
    }
    const qs = params.toString();
    return qs ? `/expenses?${qs}` : "/expenses";
  }
  return `/expenses?period=${encodeURIComponent(period)}`;
}

function getTopCategory(items) {
  if (!items.length) {
    return "None";
  }
  const totals = {};
  for (const item of items) {
    const cat = item.category || "Others";
    totals[cat] = (totals[cat] || 0) + Number(item.amount || 0);
  }
  let topName = "None";
  let topAmount = -1;
  for (const [cat, sum] of Object.entries(totals)) {
    if (sum > topAmount) {
      topName = cat;
      topAmount = sum;
    }
  }
  return topName;
}

export default function App() {
  const [token, setTokenState] = useState(() => getToken());
  const [userEmail, setUserEmailState] = useState(() => getUserEmail());
  const [expenses, setExpenses] = useState([]);
  const [loadingExpenses, setLoadingExpenses] = useState(false);
  const [listError, setListError] = useState("");
  const [period, setPeriod] = useState("all");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("All");
  const [searchQuery, setSearchQuery] = useState("");
  const [editingExpense, setEditingExpense] = useState(null);
  const [refreshTick, setRefreshTick] = useState(0);

  const handleLogout = useCallback(() => {
    clearToken();
    setTokenState(null);
    setUserEmailState("");
    setExpenses([]);
    setListError("");
    setPeriod("all");
    setStartDate("");
    setEndDate("");
    setCategoryFilter("All");
    setSearchQuery("");
    setEditingExpense(null);
  }, []);

  useEffect(() => {
    if (!token) {
      return;
    }

    let active = true;

    async function fetchExpenses() {
      setListError("");
      setLoadingExpenses(true);

      try {
        const path = buildExpensesPath(period, startDate, endDate);
        const data = await apiRequest(path);
        if (active) {
          setExpenses(data.expenses || []);
        }
      } catch (err) {
        if (active) {
          if (err.status === 401) {
            handleLogout();
            return;
          }
          setListError(err.message);
        }
      } finally {
        if (active) {
          setLoadingExpenses(false);
        }
      }
    }

    fetchExpenses();

    return () => {
      active = false;
    };
  }, [token, period, startDate, endDate, refreshTick, handleLogout]);

  function handleAuthSuccess(loginData) {
    setTokenState(loginData.access_token);
    setUserEmailState(loginData.email || getUserEmail());
  }

  function handleExpenseCreated(createdExpense) {
    if (!createdExpense) {
      return;
    }
    if (period === "all") {
      setExpenses((prev) => [createdExpense, ...prev]);
    } else {
      setRefreshTick((t) => t + 1);
    }
  }

  function handleExpenseUpdated(updatedExpense) {
    setEditingExpense(null);
    if (!updatedExpense) {
      return;
    }
    if (period === "all") {
      setExpenses((prev) =>
        prev.map((item) =>
          item.id === updatedExpense.id ? updatedExpense : item,
        ),
      );
    } else {
      setRefreshTick((t) => t + 1);
    }
  }

  function handleExpenseDeleted(deletedId) {
    if (editingExpense && editingExpense.id === deletedId) {
      setEditingExpense(null);
    }
    setExpenses((prev) => prev.filter((item) => item.id !== deletedId));
  }

  function handleEditExpense(expense) {
    setEditingExpense(expense);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function handleResetFilters() {
    setPeriod("all");
    setStartDate("");
    setEndDate("");
    setCategoryFilter("All");
    setSearchQuery("");
  }

  const normalizedSearch = searchQuery.trim().toLowerCase();
  const visibleExpenses = expenses.filter((item) => {
    const matchesCategory =
      categoryFilter === "All" || item.category === categoryFilter;
    const matchesSearch =
      !normalizedSearch ||
      String(item.title || "")
        .toLowerCase()
        .includes(normalizedSearch);
    return matchesCategory && matchesSearch;
  });

  const totalSpend = visibleExpenses.reduce(
    (sum, item) => sum + Number(item.amount || 0),
    0,
  );
  const topCategory = getTopCategory(visibleExpenses);
  const isFiltered =
    period !== "all" || categoryFilter !== "All" || Boolean(normalizedSearch);

  if (!token) {
    return (
      <main className="min-h-screen bg-stone-50 flex flex-col justify-center px-4 sm:px-6 py-12">
        <div className="max-w-md w-full mx-auto mb-6 text-center">
          <h1 className="text-2xl font-semibold tracking-tight text-stone-900">
            Expense Tracker
          </h1>
          <p className="mt-1 text-sm text-stone-500">
            Clear personal spending records, built cleanly.
          </p>
        </div>
        <AuthForm onAuthSuccess={handleAuthSuccess} />
      </main>
    );
  }

  return (
    <main className="min-h-screen bg-stone-50">
      <div className="max-w-4xl mx-auto px-4 sm:px-6 py-8 sm:py-12 space-y-6">
        <header className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 pb-3 border-b border-stone-200/80">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight text-stone-900">
              Expense Tracker
            </h1>
            <p className="mt-0.5 text-sm text-stone-500">
              {userEmail
                ? `Signed in as ${userEmail}`
                : "Personal spending ledger"}
            </p>
          </div>

          <div className="flex items-center gap-3 self-start sm:self-auto">
            <div className="inline-flex items-center gap-2 rounded-lg bg-white border border-stone-200/80 shadow-xs px-3.5 py-1.5 text-sm">
              <span className="text-stone-500">Total</span>
              <span className="font-semibold text-stone-900 tabular-nums">
                ${totalSpend.toFixed(2)}
              </span>
            </div>

            <button
              type="button"
              onClick={handleLogout}
              className="rounded-lg border border-stone-200 bg-white hover:bg-stone-100 text-stone-700 text-sm font-medium px-3.5 py-1.5 transition-colors duration-150 cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-600"
            >
              Log Out
            </button>
          </div>
        </header>

        <ExpenseForm
          key={editingExpense ? editingExpense.id : "new"}
          editingExpense={editingExpense}
          onExpenseCreated={handleExpenseCreated}
          onExpenseUpdated={handleExpenseUpdated}
          onCancelEdit={() => setEditingExpense(null)}
          onUnauthorized={handleLogout}
        />

        <section
          aria-label="Spending summary"
          className="grid grid-cols-3 gap-3"
        >
          <div className="bg-white border border-stone-200/80 rounded-xl shadow-xs px-4 py-3">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-stone-500">
              In View
            </p>
            <p className="mt-1 text-lg sm:text-xl font-semibold text-stone-900 tabular-nums">
              ${totalSpend.toFixed(2)}
            </p>
          </div>
          <div className="bg-white border border-stone-200/80 rounded-xl shadow-xs px-4 py-3">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-stone-500">
              Entries
            </p>
            <p className="mt-1 text-lg sm:text-xl font-semibold text-stone-900 tabular-nums">
              {visibleExpenses.length}
            </p>
          </div>
          <div className="bg-white border border-stone-200/80 rounded-xl shadow-xs px-4 py-3">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-stone-500">
              Top Category
            </p>
            <p className="mt-1 text-lg sm:text-xl font-semibold text-stone-900 truncate">
              {topCategory}
            </p>
          </div>
        </section>

        <FilterBar
          period={period}
          startDate={startDate}
          endDate={endDate}
          categoryFilter={categoryFilter}
          searchQuery={searchQuery}
          onPeriodChange={setPeriod}
          onStartDateChange={setStartDate}
          onEndDateChange={setEndDate}
          onCategoryFilterChange={setCategoryFilter}
          onSearchQueryChange={setSearchQuery}
          onResetAll={handleResetFilters}
        />

        {listError && (
          <div
            role="alert"
            className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
          >
            {listError}
          </div>
        )}

        <ExpenseTable
          expenses={visibleExpenses}
          loading={loadingExpenses}
          isFiltered={isFiltered}
          editingId={editingExpense?.id ?? null}
          onEditExpense={handleEditExpense}
          onExpenseDeleted={handleExpenseDeleted}
          onUnauthorized={handleLogout}
        />
      </div>
    </main>
  );
}
