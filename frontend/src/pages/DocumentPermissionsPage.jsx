import { useCallback, useEffect, useMemo, useState } from "react";
import { apiError, documentsApi, orgApi } from "../services/api";
import { useAsync } from "../hooks/useAsync.js";
import { ErrorBanner, InfoBanner, LoadingBlock, PageHeader } from "../components/ui.jsx";

const ROLES = ["ADMIN", "MANAGER", "EMPLOYEE"];

export default function DocumentPermissionsPage() {
  const documents = useAsync(useCallback(() => documentsApi.list(), []), []);
  const members = useAsync(useCallback(() => orgApi.members(), []), []);
  const [documentId, setDocumentId] = useState("");
  const [permissions, setPermissions] = useState([]);
  const [form, setForm] = useState({ org: false, roles: new Set(), users: new Set() });
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    if (!documentId && documents.data?.length) setDocumentId(documents.data[0].id);
  }, [documents.data, documentId]);

  useEffect(() => {
    if (!documentId) return;
    setLoadingDetail(true);
    setError(null);
    setSaved(false);
    documentsApi
      .permissions(documentId)
      .then((rows) => {
        setPermissions(rows);
        const org = rows.some((r) => r.level === "org");
        const roles = new Set(rows.filter((r) => r.level === "role").map((r) => r.role));
        const users = new Set(rows.filter((r) => r.level === "user").map((r) => String(r.user_id)));
        setForm({ org, roles, users });
      })
      .catch((err) => setError(apiError(err)))
      .finally(() => setLoadingDetail(false));
  }, [documentId]);

  const currentDoc = useMemo(
    () => (documents.data || []).find((doc) => doc.id === documentId),
    [documents.data, documentId]
  );

  const toggle = (setKey, value) => {
    setSaved(false);
    const next = new Set(form[setKey]);
    if (next.has(value)) next.delete(value);
    else next.add(value);
    setForm({ ...form, [setKey]: next });
  };

  const save = async () => {
    setSaving(true);
    setError(null);
    setSaved(false);
    const payload = [];
    if (form.org) payload.push({ level: "org" });
    form.roles.forEach((role) => payload.push({ level: "role", role }));
    form.users.forEach((userId) => payload.push({ level: "user", user_id: userId }));
    try {
      setPermissions(await documentsApi.setPermissions(documentId, payload));
      setSaved(true);
    } catch (err) {
      setError(apiError(err));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div>
      <PageHeader
        title="Document permissions"
        subtitle="Grants are additive: organization-wide, role-based and per-user access combine."
      />
      <ErrorBanner message={error} />
      <InfoBanner message="Admins and the document owner always keep access, regardless of the rows below. With no rows selected the document is private to owner and admins." />

      {documents.loading || members.loading ? (
        <LoadingBlock />
      ) : documents.data?.length === 0 ? (
        <p className="text-sm text-slate-500">No documents uploaded yet.</p>
      ) : (
        <div className="grid gap-6 lg:grid-cols-3">
          <section className="card p-5">
            <label className="label">Document</label>
            <select className="input" value={documentId} onChange={(e) => setDocumentId(e.target.value)}>
              {(documents.data || []).map((doc) => (
                <option key={doc.id} value={doc.id}>
                  {doc.filename}
                </option>
              ))}
            </select>
            {currentDoc && (
              <div className="mt-4 space-y-1 text-xs text-slate-500">
                <p>Owner: {currentDoc.owner_email}</p>
                <p>Status: {currentDoc.status}</p>
              </div>
            )}
          </section>

          <section className="card space-y-5 p-5 lg:col-span-2">
            {loadingDetail ? (
              <LoadingBlock label="Loading permissions…" />
            ) : (
              <>
                <div>
                  <label className="flex items-center gap-3">
                    <input
                      type="checkbox"
                      checked={form.org}
                      onChange={() => setForm({ ...form, org: !form.org })}
                      className="h-4 w-4 rounded border-slate-300"
                    />
                    <span className="text-sm font-medium text-slate-700">
                      Organization-wide access (every member)
                    </span>
                  </label>
                </div>

                <div>
                  <p className="label">Role-based access</p>
                  <div className="flex flex-wrap gap-4">
                    {ROLES.map((role) => (
                      <label key={role} className="flex items-center gap-2 text-sm">
                        <input
                          type="checkbox"
                          checked={form.roles.has(role)}
                          onChange={() => toggle("roles", role)}
                          className="h-4 w-4 rounded border-slate-300"
                        />
                        {role}
                      </label>
                    ))}
                  </div>
                </div>

                <div>
                  <p className="label">Specific user access</p>
                  <div className="grid gap-2 sm:grid-cols-2">
                    {(members.data || []).map((member) => (
                      <label key={member.membership_id} className="flex items-center gap-2 rounded border border-slate-200 px-3 py-2 text-sm">
                        <input
                          type="checkbox"
                          checked={form.users.has(String(member.user_id))}
                          onChange={() => toggle("users", String(member.user_id))}
                          className="h-4 w-4 rounded border-slate-300"
                        />
                        <span className="truncate">
                          {member.full_name} <span className="text-xs text-slate-400">({member.role})</span>
                        </span>
                      </label>
                    ))}
                  </div>
                </div>

                {saved && (
                  <p className="text-sm font-medium text-emerald-600">Permissions saved.</p>
                )}

                <div className="flex justify-end">
                  <button className="btn-primary" onClick={save} disabled={saving || !documentId}>
                    {saving ? "Saving…" : "Save permissions"}
                  </button>
                </div>
              </>
            )}
          </section>
        </div>
      )}
    </div>
  );
}
