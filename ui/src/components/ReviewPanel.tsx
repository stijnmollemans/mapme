import { type FormEvent, useState } from "react";
import { setReview, withdrawReview } from "../api";
import { type Lang, translator } from "../i18n";
import type { TraceView } from "../types";

/** The last name used, for a series of reviews. Only in memory, gone after a reload (GDPR). */
let lastReviewer = "";

/** A person approves or rejects the analysis (spec-fase5 K1-K3). */
export function ReviewPanel({ trace, lang, onTrace, onError }: {
  trace: TraceView; lang: Lang; onTrace: (t: TraceView) => void; onError: (msg: string) => void;
}) {
  const t = translator(lang);
  const [reviewer, setReviewer] = useState(lastReviewer);
  const [remark, setRemark] = useState("");
  const [busy, setBusy] = useState(false);
  const { review } = trace;

  async function save(action: () => Promise<TraceView>) {
    setBusy(true);
    try {
      onTrace(await action());
      setRemark("");
    } catch (err) {
      onError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const button = (e.nativeEvent as SubmitEvent).submitter as HTMLButtonElement | null;
    const verdict = button?.value === "rejected" ? "rejected" : "approved";
    lastReviewer = reviewer.trim();
    void save(() => setReview(trace.id, { verdict, reviewer: lastReviewer, remark: remark.trim() }));
  }

  const form = (
    <form onSubmit={submit}>
      <label>
        {t("reviewer")}
        <input value={reviewer} onChange={(e) => setReviewer(e.target.value)} maxLength={120} required />
      </label>
      <label>
        {t("reviewRemark")}
        <textarea value={remark} onChange={(e) => setRemark(e.target.value)} rows={2} maxLength={2000} />
      </label>
      <div className="review-actions">
        <button type="submit" value="approved" disabled={busy || !reviewer.trim()}>{t("approve")}</button>
        <button type="submit" value="rejected" disabled={busy || !reviewer.trim()}>{t("reject")}</button>
      </div>
    </form>
  );

  return (
    <section className="review" aria-label={t("review")}>
      <h2>{t("review")}</h2>
      {review && (
        <>
          <p>
            <strong>{t(review.verdict)}</strong> {t("reviewBy")} {review.reviewer},{" "}
            {new Date(review.date).toLocaleString(lang === "nl" ? "nl-BE" : "en-GB",
              { dateStyle: "long", timeStyle: "short" })}
          </p>
          {review.remark && <p className="review-remark">{review.remark}</p>}
          {review.outdated && <p className="warning-inline" role="status">⚠ {t("reviewOutdated")}</p>}
          <button type="button" disabled={busy} onClick={() => void save(() => withdrawReview(trace.id))}>
            {t("reviewWithdraw")}
          </button>
        </>
      )}
      {!review && <p className="note">{t("reviewNote")}</p>}
      {(!review || review.outdated) && form}
      <p className="note">{t("reviewDisclaimer")}</p>
    </section>
  );
}
