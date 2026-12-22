import { useEffect, useState } from "react";
import { type Lang, translator } from "../i18n";
import { Icon } from "./Icon";

/** The desktop app reports where it saved an export (desktop/src-tauri/src/main.rs). */
export function SavedNotice({ lang }: { lang: Lang }) {
  const t = translator(lang);
  const [saved, setSaved] = useState<{ path: string | null } | null>(null);
  useEffect(() => {
    const show = (e: Event) => setSaved((e as CustomEvent<{ path: string | null }>).detail);
    window.addEventListener("mapme:saved", show);
    return () => window.removeEventListener("mapme:saved", show);
  }, []);

  // The status region is always there: a screen reader only announces a change in one it knows.
  return (
    <div className={saved ? "saved" : undefined}>
      <p role="status">{saved && (saved.path ? `${t("savedAt")} ${saved.path}` : t("notSaved"))}</p>
      {saved && (
        <button type="button" className="icon-button" aria-label={t("dismiss")} title={t("dismiss")}
          onClick={() => setSaved(null)}><Icon name="close" /></button>
      )}
    </div>
  );
}
