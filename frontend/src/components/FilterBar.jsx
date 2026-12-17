import { CATEGORIES } from "../constants.js";

const PERIOD_OPTIONS = [
  { value: "all", label: "All" },
  { value: "week", label: "Past Week" },
  { value: "month", label: "Past Month" },
  { value: "3months", label: "Last 3 Months" },
  { value: "custom", label: "Custom" },
];

export default function FilterBar({
  period,
  startDate,
  endDate,
  categoryFilter,
  searchQuery,
  onPeriodChange,
  onStartDateChange,
  onEndDateChange,
  onCategoryFilterChange,
  onSearchQueryChange,
  onResetAll,
}) {
  const hasActiveFilters =
    period !== "all" ||
    Boolean(startDate) ||
    Boolean(endDate) ||
    categoryFilter !== "All" ||
    Boolean(searchQuery.trim());

  return (
    <section
      aria-label="Expense filters"
      className="bg-white border border-stone-200/80 rounded-xl shadow-xs p-3.5 sm:px-5 flex flex-col gap-3"
    >
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <span className="text-xs font-semibold uppercase tracking-wider text-stone-500">
          Time Range
        </span>

        <div className="flex flex-wrap gap-1 p-1 bg-stone-100 rounded-lg border border-stone-200/60">
          {PERIOD_OPTIONS.map((option) => {
            const active = period === option.value;
            return (
              <button
                key={option.value}
                type="button"
                aria-pressed={active}
                onClick={() => onPeriodChange(option.value)}
                className={`px-3 py-1.5 text-xs sm:text-sm font-medium rounded-md transition-colors duration-150 cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-600 ${
                  active
                    ? "bg-emerald-700 text-white shadow-xs"
                    : "text-stone-600 hover:text-stone-900 hover:bg-white/70"
                }`}
              >
                {option.label}
              </button>
            );
          })}
        </div>
      </div>

      <div className="pt-2.5 border-t border-stone-100 flex flex-col sm:flex-row sm:items-end justify-between gap-3">
        <div className="flex flex-wrap items-end gap-3 flex-1">
          <div className="w-full sm:w-56">
            <label
              htmlFor="filter_search"
              className="block text-[11px] font-semibold uppercase tracking-wider text-stone-500 mb-1"
            >
              Search
            </label>
            <input
              id="filter_search"
              type="text"
              placeholder="Search by title..."
              value={searchQuery}
              onChange={(e) => onSearchQueryChange(e.target.value)}
              className="w-full rounded-lg border border-stone-300 bg-white px-3 py-1.5 text-sm text-stone-900 placeholder:text-stone-400 focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-600 focus-visible:border-emerald-600"
            />
          </div>

          <div className="w-full sm:w-44">
            <label
              htmlFor="filter_category"
              className="block text-[11px] font-semibold uppercase tracking-wider text-stone-500 mb-1"
            >
              Category
            </label>
            <select
              id="filter_category"
              value={categoryFilter}
              onChange={(e) => onCategoryFilterChange(e.target.value)}
              className="w-full rounded-lg border border-stone-300 bg-white px-3 py-1.5 text-sm text-stone-900 focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-600 focus-visible:border-emerald-600"
            >
              <option value="All">All Categories</option>
              {CATEGORIES.map((cat) => (
                <option key={cat} value={cat}>
                  {cat}
                </option>
              ))}
            </select>
          </div>

          {period === "custom" && (
            <>
              <div>
                <label
                  htmlFor="filter_start_date"
                  className="block text-[11px] font-semibold uppercase tracking-wider text-stone-500 mb-1"
                >
                  From
                </label>
                <input
                  id="filter_start_date"
                  type="date"
                  value={startDate}
                  onChange={(e) => onStartDateChange(e.target.value)}
                  className="rounded-lg border border-stone-300 bg-white px-3 py-1.5 text-sm text-stone-900 tabular-nums focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-600 focus-visible:border-emerald-600"
                />
              </div>

              <div>
                <label
                  htmlFor="filter_end_date"
                  className="block text-[11px] font-semibold uppercase tracking-wider text-stone-500 mb-1"
                >
                  To
                </label>
                <input
                  id="filter_end_date"
                  type="date"
                  value={endDate}
                  onChange={(e) => onEndDateChange(e.target.value)}
                  className="rounded-lg border border-stone-300 bg-white px-3 py-1.5 text-sm text-stone-900 tabular-nums focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-600 focus-visible:border-emerald-600"
                />
              </div>
            </>
          )}
        </div>

        {hasActiveFilters && (
          <button
            type="button"
            onClick={onResetAll}
            className="self-start sm:self-auto px-3 py-1.5 text-xs font-medium text-stone-600 hover:text-stone-900 border border-stone-200 hover:bg-stone-100 rounded-lg transition-colors cursor-pointer"
          >
            Reset filters
          </button>
        )}
      </div>
    </section>
  );
}
