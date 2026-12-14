"use client";

import { useEffect, useRef, useState } from "react";
import { DotsThree } from "@phosphor-icons/react";

export type MenuItem = { label: string; icon?: React.ReactNode; danger?: boolean; onSelect: () => void };

export function Menu({ label, items, className = "" }: { label: string; items: MenuItem[]; className?: string }) {
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const button = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!open) return;
    root.current?.querySelector<HTMLButtonElement>("[role=menuitem]")?.focus();
    const outside = (e: PointerEvent) => { if (!root.current?.contains(e.target as Node)) setOpen(false); };
    document.addEventListener("pointerdown", outside);
    return () => document.removeEventListener("pointerdown", outside);
  }, [open]);

  const onKeyDown = (e: React.KeyboardEvent) => {
    if (!open) return;
    if (e.key === "Escape" || e.key === "Tab") {
      setOpen(false);
      if (e.key === "Escape") { e.stopPropagation(); button.current?.focus(); }
      return;
    }
    const options = Array.from(root.current?.querySelectorAll<HTMLButtonElement>("[role=menuitem]") ?? []);
    const index = options.indexOf(document.activeElement as HTMLButtonElement);
    const next = e.key === "ArrowDown" ? index + 1 : e.key === "ArrowUp" ? index - 1 : e.key === "Home" ? 0 : e.key === "End" ? options.length - 1 : null;
    if (next === null) return;
    e.preventDefault();
    options[(next + options.length) % options.length]?.focus();
  };

  return (
    <div ref={root} className={`relative ${open ? "z-40" : ""} ${className}`} onKeyDown={onKeyDown}>
      <button ref={button} type="button" className="icon-btn" aria-haspopup="menu" aria-expanded={open} aria-label={label} onClick={() => setOpen((v) => !v)}>
        <DotsThree size={20} weight="bold" aria-hidden />
      </button>
      {open && (
        <div role="menu" aria-label={label} className="absolute right-0 top-full z-50 mt-1 min-w-44 rounded-base border border-border-default bg-shell-secondary p-1 shadow-level-2">
          {items.map((item) => (
            <button key={item.label} type="button" role="menuitem" tabIndex={-1} onClick={() => { setOpen(false); item.onSelect(); }}
              className={`flex w-full items-center gap-2.5 rounded-sm px-3 py-2 text-left text-sm focus:bg-shell-secondary-alt focus:outline-none hover:bg-shell-secondary-alt ${item.danger ? "text-semantic-danger" : "text-text-secondary hover:text-text-primary"}`}>
              {item.icon}{item.label}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
