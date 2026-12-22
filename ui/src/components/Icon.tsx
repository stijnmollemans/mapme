/** Small inline line icons (no icon font or external file; the CSP allows only our own files). */
const PATHS = {
  plus: "M12 5v14M5 12h14",
  minus: "M5 12h14",
  fit: "M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5",
  history: "M3 12a9 9 0 1 0 3-6.7M3 4v5h5M12 7v5l3 2",
  download: "M12 4v11M7 11l5 5 5-5M5 20h14",
  graph: "M12 12 6 6M12 12l6-6M12 12v7M12 14a2 2 0 1 0 0-4 2 2 0 0 0 0 4ZM5 7a2 2 0 1 0 0-4 2 2 0 0 0 0 4ZM19 7a2 2 0 1 0 0-4 2 2 0 0 0 0 4ZM12 22a1.5 1.5 0 1 0 0-3 1.5 1.5 0 0 0 0 3Z",
  list: "M9 6h11M9 12h11M9 18h11M4 6h.01M4 12h.01M4 18h.01",
  compare: "M4 5h6v14H4zM14 5h6v14h-6z",
  internals: "M4 7l8-4 8 4-8 4zM4 12l8 4 8-4M4 17l8 4 8-4",
  previous: "M15 5l-7 7 7 7",
  next: "M9 5l7 7-7 7",
  close: "M6 6l12 12M18 6 6 18",
} as const;

export function Icon({ name }: { name: keyof typeof PATHS }) {
  return (
    <svg className="icon" viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" fill="none"
      stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round">
      <path d={PATHS[name]} />
    </svg>
  );
}

/** The spider diagram in miniature. */
export function Logo() {
  return (
    <svg className="logo" viewBox="0 0 32 32" width="32" height="32" aria-hidden="true">
      <path d="M16 16V5M16 16l10-4M16 16l7 9M16 16l-7 9M16 16 6 12" stroke="#94a3c4" strokeWidth="1.6" />
      <circle cx="16" cy="16" r="5" fill="#1e3a8a" />
      <circle cx="16" cy="5" r="3" fill="#2563eb" />
      <circle cx="26" cy="12" r="3" fill="#6b7280" />
      <circle cx="23" cy="25" r="3" fill="#dc2626" />
      <circle cx="9" cy="25" r="3" fill="#d97706" />
      <circle cx="6" cy="12" r="3" fill="#15803d" />
    </svg>
  );
}
