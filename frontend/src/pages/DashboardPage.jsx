import { useCallback } from "react";
import { Link } from "react-router-dom";
import { documentsApi, metaApi, orgApi } from "../services/api";
import { useAsync } from "../hooks/useAsync.js";
import { useAuth } from "../context/AuthContext.jsx";
import {
  EmptyState,
  ErrorBanner,
  InfoBanner,
  LoadingBlock,
  PageHeader,
  StatCard,
  StatusBadge,
} from "../components/ui.jsx";

export default function DashboardPage() {
  const { user } = useAuth();

  const stats = useAsync(useCallback(() => documentsApi.stats(), []), []);
  const org = useAsync(useCallback(() => orgApi.current(), []), []);
  const documents = useAsync(useCallback(() => documentsApi.list(), []), []);
  const config = useAsync(useCallback(() => metaApi.config(), []), []);

  const banner = (() => {
    const ai = config.data?.ai;
    if (!ai) return null;
    if (!ai.llm_configured && ai.embedding_provider === "local") {
      return "AI providers are not configured. Retrieval uses the offline fallback embeddings and generated answers are disabled. Set EMBEDDING_PROVIDER/EMBEDDING_API_KEY and LLM_PROVIDER/LLM_API_KEY in .env to enable full AI.";
    }
    if (!ai.llm_configured) {
      return "Answer generation is disabled (LLM_PROVIDER=none). Retrieved citations are still shown. Configure LLM_API_KEY to enable generated answers.";
    }
    if (ai.embedding_provider === "local") {
      return "Embeddings use the offline fallback provider; set EMBEDDING_PROVIDER=openai with an API key for semantic retrieval quality.";
    }
    return null;
  })();

  const recent = (documents.data || []).slice(0, 5);

  return (
    <div>
      <PageHeader
        title={`Welcome back, ${user?.full_name?.split(" ")[0] || ""}`}
        subtitle={`Organization: ${org.data?.name ?? user?.organization_name}`}
        actions={
          <>
            <Link to="/chat" className="btn-secondary">Ask DocuMind</Link>
            {user?.role !== "EMPLOYEE" && (
              <Link to="/documents/upload" className="btn-primary">Upload document</Link>
            )}
          </>
        }
      />
      <ErrorBanner message={stats.error?.message} />
      <InfoBanner message={banner} />

      {stats.loading ? (
        <LoadingBlock label="Loading dashboard…" />
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <StatCard label="Total documents" value={stats.data?.total_documents ?? 0} />
            <StatCard label="Processed" value={stats.data?.processed_documents ?? 0} hint="ready for retrieval" />
            <StatCard label="Processing / failed" value={`${stats.data?.processing_documents ?? 0} / ${stats.data?.failed_documents ?? 0}`} />
            <StatCard label="Team members" value={stats.data?.total_members ?? 0} />
          </div>

          <div className="mt-8 grid gap-6 lg:grid-cols-3">
            <section className="card p-5 lg:col-span-2">
              <h2 className="mb-3 text-sm font-semibold text-slate-700">Recent documents</h2>
              {documents.loading ? (
                <LoadingBlock />
              ) : recent.length === 0 ? (
                <EmptyState
                  title="No documents yet"
                  description="Upload your first PDF to make it searchable by DocuMind."
                  action={
                    user?.role !== "EMPLOYEE" && (
                      <Link to="/documents/upload" className="btn-primary mt-3">Upload PDF</Link>
                    )
                  }
                />
              ) : (
                <ul className="divide-y divide-slate-100">
                  {recent.map((doc) => (
                    <li key={doc.id} className="flex items-center justify-between gap-3 py-2.5">
                      <div className="min-w-0">
                        <p className="truncate text-sm font-medium text-slate-800">{doc.filename}</p>
                        <p className="text-xs text-slate-500">
                          uploaded by {doc.owner_email} · {new Date(doc.created_at).toLocaleString()}
                        </p>
                      </div>
                      <StatusBadge status={doc.status} />
                    </li>
                  ))}
                </ul>
              )}
            </section>
            <section className="card p-5">
              <h2 className="mb-3 text-sm font-semibold text-slate-700">Quick actions</h2>
              <div className="space-y-2 text-sm">
                <Link to="/chat" className="block rounded-lg border border-slate-200 px-3 py-2 hover:border-indigo-300 hover:bg-indigo-50/40">
                  💬 Ask a question across your permitted documents
                </Link>
                {user?.role !== "EMPLOYEE" && (
                  <Link to="/documents/upload" className="block rounded-lg border border-slate-200 px-3 py-2 hover:border-indigo-300 hover:bg-indigo-50/40">
                    ⬆ Upload a new PDF
                  </Link>
                )}
                {user?.role === "ADMIN" && (
                  <>
                    <Link to="/documents/permissions" className="block rounded-lg border border-slate-200 px-3 py-2 hover:border-indigo-300 hover:bg-indigo-50/40">
                      🔒 Manage document permissions
                    </Link>
                    <Link to="/team" className="block rounded-lg border border-slate-200 px-3 py-2 hover:border-indigo-300 hover:bg-indigo-50/40">
                      👥 Manage team members
                    </Link>
                  </>
                )}
              </div>
            </section>
          </div>
        </>
      )}
    </div>
  );
}
