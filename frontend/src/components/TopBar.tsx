import type { ReactNode } from "react";
import { GraduationCap, Menu, MessageSquareText } from "lucide-react";

export type View = "chat" | "study";

interface TopBarProps {
  view: View;
  onViewChange: (view: View) => void;
  subtitle: string;
  onOpenSidebar: () => void;
  actions?: ReactNode;
}

const TABS: { view: View; label: string; icon: ReactNode }[] = [
  { view: "chat", label: "Chat", icon: <MessageSquareText className="h-4 w-4" /> },
  { view: "study", label: "Estudio", icon: <GraduationCap className="h-4 w-4" /> },
];

export default function TopBar({ view, onViewChange, subtitle, onOpenSidebar, actions }: TopBarProps) {
  return (
    <header className="flex h-14 shrink-0 items-center gap-3 border-b border-zinc-200 px-4 dark:border-zinc-800">
      <button
        type="button"
        onClick={onOpenSidebar}
        className="rounded-md p-1.5 text-zinc-500 hover:bg-zinc-100 md:hidden dark:hover:bg-zinc-800"
        aria-label="Abrir panel de documentos"
      >
        <Menu className="h-5 w-5" />
      </button>

      <nav
        className="flex rounded-lg bg-zinc-100 p-0.5 dark:bg-zinc-900"
        role="tablist"
        aria-label="Modo"
      >
        {TABS.map((t) => (
          <button
            key={t.view}
            type="button"
            role="tab"
            aria-selected={view === t.view}
            onClick={() => onViewChange(t.view)}
            className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-sm font-medium transition ${
              view === t.view
                ? "bg-white text-zinc-900 shadow-sm dark:bg-zinc-800 dark:text-zinc-100"
                : "text-zinc-500 hover:text-zinc-800 dark:hover:text-zinc-200"
            }`}
          >
            {t.icon}
            {t.label}
          </button>
        ))}
      </nav>

      <p className="hidden min-w-0 truncate text-xs text-zinc-500 sm:block">{subtitle}</p>

      <div className="ml-auto flex items-center gap-1">{actions}</div>
    </header>
  );
}
