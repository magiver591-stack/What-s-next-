import { useEffect, useState, type ReactNode } from "react";
import { api, type LegalDoc } from "../api";

// First-launch legal screens. Text comes verbatim from DISCLAIMER.md and
// ACCEPTABLE_USE.md via /api/legal. Acceptance (timestamp + version + text hash)
// is stored in localStorage and in the backend database.

type Stored = Record<string, { version: string; sha256: string; accepted_at: string }>;

function clientId(): string {
  let id = localStorage.getItem("wn_client_id");
  if (!id) {
    id = "c-" + (crypto.randomUUID ? crypto.randomUUID() : Date.now().toString(36) + Math.random().toString(36).slice(2));
    localStorage.setItem("wn_client_id", id);
  }
  return id;
}

export default function ConsentGate({ children }: { children: ReactNode }) {
  const [pending, setPending] = useState<LegalDoc[] | null>(null);
  const [checked, setChecked] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  useEffect(() => {
    api.legal().then(docs => {
      const local: Stored = JSON.parse(localStorage.getItem("wn_consents") || "{}");
      setPending(docs.filter(d => !(local[d.id] && local[d.id].version === d.version && local[d.id].sha256 === d.sha256)));
    }).catch(e => setErr(String(e.message || e)));
  }, []);

  if (err) return <div className="app"><p className="err">Could not load the required notices: {err}</p></div>;
  if (pending === null) return <div className="app"><p className="muted">Loading…</p></div>;
  if (!pending.length) return <>{children}</>;

  const doc = pending[0];
  const accept = async () => {
    setBusy(true);
    try {
      const rec = await api.acceptLegal(clientId(), doc.id, doc.version);
      const local: Stored = JSON.parse(localStorage.getItem("wn_consents") || "{}");
      local[doc.id] = { version: doc.version, sha256: doc.sha256, accepted_at: rec.accepted_at };
      localStorage.setItem("wn_consents", JSON.stringify(local));
      setChecked(false);
      setPending(pending.slice(1));
    } catch (e: any) {
      setErr(String(e.message || e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="consent" role="dialog" aria-modal="true" aria-labelledby="consent-title">
      <div className="doc card">
        <div className="muted small">Notice {doc.order} · version {doc.version}</div>
        <h2 id="consent-title" aria-label={doc.title}>Before you continue</h2>
        <div className="body">{doc.body}</div>
        <label className="check">
          <input type="checkbox" checked={checked} onChange={e => setChecked(e.target.checked)} />
          <span>{doc.checkbox_label}</span>
        </label>
        <button className="btn" disabled={!checked || busy} onClick={accept}>Continue</button>
      </div>
    </div>
  );
}
