/**
 * Top navigation bar.
 * Shows the project title and a "mock" badge to indicate this is a POC.
 */
export default function Header() {
  return (
    <header className="flex items-center gap-3 bg-blue-700 px-6 py-3 text-white shadow-md">
      {/* Tableau icon placeholder */}
      <span className="text-2xl">📊</span>

      <h1 className="text-xl font-bold tracking-tight">
        Tableau + AI Chat POC
      </h1>

      {/* Badge indicating current environment */}
      <span className="rounded-full bg-blue-500 px-2 py-0.5 text-xs font-medium text-blue-100">
        MVP · Mock Mode
      </span>
    </header>
  );
}
