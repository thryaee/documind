import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { apiError, documentsApi, metaApi } from "../services/api";
import { useAsync } from "../hooks/useAsync.js";
import { ErrorBanner, InfoBanner, PageHeader } from "../components/ui.jsx";

export default function UploadDocumentPage() {
  const navigate = useNavigate();
  const config = useAsync(async () => metaApi.config(), []);
  const [file, setFile] = useState(null);
  const [busy, setBusy] = useState(false);
  const [progress, setProgress] = useState(0);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);

  const maxMb = config.data?.max_upload_mb || 20;

  const onFile = (event) => {
    setError(null);
    setResult(null);
    const selected = event.target.files?.[0] || null;
    if (selected && !selected.name.toLowerCase().endsWith(".pdf")) {
      setError("Only PDF files are accepted.");
      setFile(null);
      return;
    }
    if (selected && selected.size > maxMb * 1024 * 1024) {
      setError(`File exceeds the ${maxMb} MB upload limit.`);
      setFile(null);
      return;
    }
    setFile(selected);
  };

  const upload = async (event) => {
    event.preventDefault();
    if (!file) return;
    setBusy(true);
    setError(null);
    setProgress(0);
    try {
      const uploaded = await documentsApi.upload(file, (progressEvent) => {
        if (progressEvent.total) {
          setProgress(Math.round((progressEvent.loaded / progressEvent.total) * 100));
        }
      });
      setResult(uploaded);
    } catch (err) {
      setError(apiError(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div>
      <PageHeader
        title="Upload document"
        subtitle="PDFs are validated, extracted, chunked and embedded for retrieval."
      />
      <ErrorBanner message={error} />
      <InfoBanner message={`Server-side limit: ${maxMb} MB per PDF. Content is validated, not just the extension.`} />

      {result ? (
        <div className="card space-y-3 p-6">
          <p className="text-sm text-slate-700">
            Uploaded <span className="font-medium">{result.filename}</span>. Processing has started;
            you can follow its status on the Documents page.
          </p>
          <div className="flex gap-2">
            <button className="btn-secondary" onClick={() => { setResult(null); setFile(null); }}>
              Upload another
            </button>
            <button className="btn-primary" onClick={() => navigate("/documents")}>
              Go to documents
            </button>
          </div>
        </div>
      ) : (
        <form onSubmit={upload} className="card space-y-4 p-6">
          <div className="rounded-xl border-2 border-dashed border-slate-300 bg-slate-50 px-6 py-10 text-center">
            <p className="text-sm text-slate-600">Drag a PDF here or choose a file</p>
            <input
              type="file"
              accept="application/pdf,.pdf"
              onChange={onFile}
              className="mx-auto mt-4 block text-sm"
            />
            {file && (
              <p className="mt-3 text-xs text-slate-500">
                {file.name} · {(file.size / 1024).toFixed(0)} KB
              </p>
            )}
          </div>
          {busy && (
            <div className="h-2 w-full overflow-hidden rounded-full bg-slate-200">
              <div className="h-full bg-indigo-600 transition-all" style={{ width: `${progress}%` }} />
            </div>
          )}
          <button type="submit" className="btn-primary" disabled={!file || busy}>
            {busy ? "Uploading…" : "Upload PDF"}
          </button>
        </form>
      )}
    </div>
  );
}
