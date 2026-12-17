import { useCallback } from "react";
import { useNavigate } from "react-router-dom";
import { metaApi, orgApi } from "../services/api";
import { useAsync } from "../hooks/useAsync.js";
import { useAuth } from "../context/AuthContext.jsx";
import { LoadingBlock, PageHeader, RoleBadge } from "../components/ui.jsx";

export default function ProfilePage() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const config = useAsync(useCallback(() => metaApi.config(), []), []);
  const org = useAsync(useCallback(() => orgApi.current(), []), []);

  const ai = config.data?.ai;

  return (
    <div>
      <PageHeader title="Profile and settings" subtitle="Your account, organization and AI provider status." />
      <div className="grid gap-6 lg:grid-cols-2">
        <section className="card space-y-3 p-6">
          <h2 className="text-sm font-semibold text-slate-700">Account</h2>
          <div className="space-y-2 text-sm">
            <p><span className="text-slate-500">Name:</span> {user?.full_name}</p>
            <p><span className="text-slate-500">Email:</span> {user?.email}</p>
            <p>
              <span className="text-slate-500">Role:</span> <RoleBadge role={user?.role} />
            </p>
            <p><span className="text-slate-500">Organization:</span> {org.data?.name || user?.organization_name}</p>
            {user?.role === "ADMIN" && (
              <p className="text-xs text-slate-500">
                Members: {org.data?.member_count ?? "…"} · Documents: {org.data?.document_count ?? "…"}
              </p>
            )}
          </div>
          <button
            className="btn-secondary"
            onClick={async () => {
              await logout();
              navigate("/login");
            }}
          >
            Log out
          </button>
        </section>

        <section className="card space-y-3 p-6">
          <h2 className="text-sm font-semibold text-slate-700">AI provider status</h2>
          {config.loading ? (
            <LoadingBlock label="Checking configuration…" />
          ) : (
            <ul className="space-y-2 text-sm">
              <li>
                <span className="text-slate-500">Embedding provider:</span>{" "}
                {ai?.embedding_provider === "openai"
                  ? `OpenAI-compatible (${ai?.embedding_model})`
                  : "Local offline fallback (set EMBEDDING_PROVIDER=openai + key for semantic quality)"}
              </li>
              <li>
                <span className="text-slate-500">Embedding dimension:</span> {ai?.embedding_dim}
              </li>
              <li>
                <span className="text-slate-500">Answer generation:</span>{" "}
                {ai?.llm_configured
                  ? `enabled (${ai?.llm_model})`
                  : "disabled — set LLM_PROVIDER=openai and LLM_API_KEY in the backend .env"}
              </li>
              <li className="text-xs text-slate-500">
                Upload limit: {config.data?.max_upload_mb} MB per PDF.
              </li>
            </ul>
          )}
        </section>
      </div>
    </div>
  );
}
