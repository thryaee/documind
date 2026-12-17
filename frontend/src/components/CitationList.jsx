import { useEffect, useState } from "react";
import { documentsApi, apiError } from "../services/api";
import { Modal } from "./ui.jsx";

function CitationCard({ citation, onOpen }) {
  return (
    <button
      onClick={() => onOpen(citation)}
      className="w-full rounded-lg border border-slate-200 bg-slate-50 p-3 text-left transition hover:border-indigo-300 hover:bg-indigo-50/40"
    >
      <p className="text-xs font-semibold text-indigo-700">
        {citation.document_name} · page {citation.page_number}
      </p>
      <p className="mt-1 line-clamp-3 text-xs text-slate-600">{citation.excerpt}</p>
    </button>
  );
}

export default function CitationList({ citations }) {
  const [active, setActive] = useState(null);
  const [chunks, setChunks] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!active) return;
    setLoading(true);
    setError(null);
    documentsApi
      .chunks(active.document_id, { page_number: active.page_number })
      .then(setChunks)
      .catch((err) => setError(apiError(err)))
      .finally(() => setLoading(false));
  }, [active]);

  if (!citations || citations.length === 0) return null;

  return (
    <div className="mt-3 space-y-2">
      <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">Sources</p>
      <div className="grid gap-2 sm:grid-cols-2">
        {citations.map((citation, index) => (
          <CitationCard key={`${citation.document_id}-${citation.page_number}-${index}`} citation={citation} onOpen={setActive} />
        ))}
      </div>
      <Modal open={Boolean(active)} title={active ? `${active.document_name} — page ${active.page_number}` : ""} onClose={() => setActive(null)}>
        {error && <p className="text-sm text-red-600">{error}</p>}
        {loading && <p className="text-sm text-slate-500">Loading source text…</p>}
        {chunks?.map((chunk) => (
          <div key={chunk.id} className="mb-3 rounded-lg bg-slate-50 p-3 text-sm text-slate-700">
            {chunk.content}
          </div>
        ))}
        {!loading && !error && chunks && chunks.length === 0 && (
          <p className="text-sm text-slate-500">No stored text for this page.</p>
        )}
      </Modal>
    </div>
  );
}
