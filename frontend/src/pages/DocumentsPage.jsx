import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { apiError, documentsApi } from "../services/api";
import { useAuth } from "../context/AuthContext.jsx";
import { useAsync } from "../hooks/useAsync.js";
import {
  EmptyState,
  ErrorBanner,
  LoadingBlock,
  Modal,
  PageHeader,
  StatusBadge,
} from "../components/ui.jsx";

const STATUS_OPTIONS = ["", "PENDING", "PROCESSING", "COMPLETED", "FAILED"];

export default function DocumentsPage() {
  const { user } = useAuth();
  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [detail, setDetail] = useState(null);
  const [deleting, setDeleting] = useState(null);
  const [actionError, setActionError] = useState(null);

  const documents = useAsync(
    useCallback(
      () => documentsApi.list({ q: query || undefined, doc_status: statusFilter || undefined }),
      [query, statusFilter]
    ),
    [query, statusFilter]
  );

  // Poll while any document is still processing so statuses update live.
  useEffect(() => {
    const pending = (documents.data || []).some((doc) =>
      ["PENDING", "PROCESSING"].includes(doc.status)
    );
    if (!pending) return undefined;
    const timer = setInterval(() => documents.refresh(), 3000);
    return () => clearInterval(timer);
  }, [documents.data, documents.refresh]);

  const openDetail = async (id) => {
    setActionError(null);
    try {
      setDetail(await documentsApi.get(id));
    } catch (err) {
      setActionError(apiError(err));
    }
  };

  const confirmDelete = async () => {
    if (!deleting) return;
    setActionError(null);
    try {
      await documentsApi.remove(deleting.id);
      setDeleting(null);
      documents.refresh();
    } catch (err) {
      setActionError(apiError(err));
      setDeleting(null);
    }
  };

  const canDelete = (doc) => user?.role === "ADMIN" || doc.owner_email === user?.email;

  return (
    <div>
      <PageHeader
        title="Documents"
        subtitle="PDFs uploaded to your organization. Listing respects your permissions."
        actions={user?.role !== "EMPLOYEE" ? (
          <Link to="/documents/upload" className="btn-primary">Upload PDF</Link>
        ) : null}
      />
      <ErrorBanner message={actionError} />
      <div className="mb-4 flex flex-wrap gap-3">
        <input
          className="input max-w-xs"
          placeholder="Search by filename…"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        <select
          className="input max-w-[180px]"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
        >
          {STATUS_OPTIONS.map((option) => (
            <option key={option} value={option}>
              {option || "All statuses"}
            </option>
          ))}
        </select>
      </div>

      <div className="card overflow-hidden">
        {documents.loading ? (
          <LoadingBlock />
        ) : documents.error ? (
          <div className="p-6 text-sm text-red-600">{apiError(documents.error)}</div>
        ) : (documents.data || []).length === 0 ? (
          <EmptyState
            title="No documents match"
            description="Adjust your filters, or upload a PDF to get started."
          />
        ) : (
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-4 py-3">Name</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Owner</th>
                <th className="px-4 py-3">Uploaded</th>
                <th className="px-4 py-3">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {(documents.data || []).map((doc) => (
                <tr key={doc.id} className="hover:bg-slate-50/70">
                  <td className="px-4 py-3">
                    <button className="font-medium text-indigo-700 hover:underline" onClick={() => openDetail(doc.id)}>
                      {doc.filename}
                    </button>
                    <p className="text-xs text-slate-400">
                      {doc.page_count} pages · {doc.chunk_count} chunks · {(doc.size_bytes / 1024).toFixed(0)} KB
                    </p>
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge status={doc.status} />
                    {doc.error_message && doc.status === "FAILED" && (
                      <p className="mt-1 max-w-[240px] truncate text-xs text-red-500" title={doc.error_message}>
                        {doc.error_message}
                      </p>
                    )}
                  </td>
                  <td className="px-4 py-3 text-slate-600">{doc.owner_email}</td>
                  <td className="px-4 py-3 text-slate-500">
                    {new Date(doc.created_at).toLocaleString()}
                  </td>
                  <td className="px-4 py-3">
                    {canDelete(doc) && (
                      <button className="btn-danger px-3 py-1 text-xs" onClick={() => setDeleting(doc)}>
                        Delete
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      <Modal open={Boolean(detail)} title={detail?.filename || ""} onClose={() => setDetail(null)}>
        {detail && (
          <div className="space-y-4 text-sm text-slate-700">
            <div className="grid grid-cols-2 gap-3 text-sm">
              <p><span className="text-slate-500">Status:</span> <StatusBadge status={detail.status} /></p>
              <p><span className="text-slate-500">Pages:</span> {detail.page_count}</p>
              <p><span className="text-slate-500">Chunks:</span> {detail.chunk_count}</p>
              <p><span className="text-slate-500">Owner:</span> {detail.owner_email}</p>
            </div>
            <div>
              <p className="mb-1 font-medium">Permissions</p>
              {detail.permissions.length === 0 ? (
                <p className="text-slate-500">
                  Private: only the owner and organization admins can access this document.
                </p>
              ) : (
                <ul className="space-y-1">
                  {detail.permissions.map((permission) => (
                    <li key={permission.id} className="rounded bg-slate-50 px-3 py-1.5 text-xs">
                      {permission.level === "org" && "Organization-wide access"}
                      {permission.level === "role" && `Role access: ${permission.role}`}
                      {permission.level === "user" && `User access: ${permission.user_email}`}
                    </li>
                  ))}
                </ul>
              )}
              {user?.role === "ADMIN" && (
                <Link
                  to="/documents/permissions"
                  className="btn-secondary mt-3 px-3 py-1 text-xs"
                >
                  Manage permissions
                </Link>
              )}
            </div>
          </div>
        )}
      </Modal>

      <Modal open={Boolean(deleting)} title="Delete document" onClose={() => setDeleting(null)}>
        <p className="text-sm text-slate-600">
          Delete “{deleting?.filename}”? Its extracted chunks and embeddings are removed as well.
        </p>
        <div className="mt-4 flex justify-end gap-2">
          <button className="btn-secondary" onClick={() => setDeleting(null)}>Cancel</button>
          <button className="btn-primary bg-red-600 hover:bg-red-700" onClick={confirmDelete}>
            Delete
          </button>
        </div>
      </Modal>
    </div>
  );
}
