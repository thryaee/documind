import { useCallback, useEffect, useState } from "react";
import { apiError, orgApi } from "../services/api";
import { useAsync } from "../hooks/useAsync.js";
import { RoleBadge, ErrorBanner, LoadingBlock, PageHeader } from "../components/ui.jsx";

const ROLES = ["ADMIN", "MANAGER", "EMPLOYEE"];

export default function TeamPage() {
  const org = useAsync(useCallback(() => orgApi.current(), []), []);
  const members = useAsync(useCallback(() => orgApi.members(), []), []);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
  const [email, setEmail] = useState("");
  const [role, setRole] = useState("EMPLOYEE");

  useEffect(() => {
    if (!notice) return undefined;
    const timer = setTimeout(() => setNotice(null), 4000);
    return () => clearTimeout(timer);
  }, [notice]);

  const addMember = async (event) => {
    event.preventDefault();
    setError(null);
    setNotice(null);
    try {
      await orgApi.addMember({ email, role });
      setEmail("");
      setNotice("Member added.");
      members.refresh();
      org.refresh();
    } catch (err) {
      setError(apiError(err));
    }
  };

  const changeRole = async (memberId, memberEmail, nextRole) => {
    setError(null);
    try {
      await orgApi.updateMember(memberId, { role: nextRole });
      setNotice(`Updated role for ${memberEmail}.`);
      members.refresh();
    } catch (err) {
      setError(apiError(err));
      members.refresh();
    }
  };

  return (
    <div>
      <PageHeader title="Team management" subtitle="Members, roles and organization membership." />
      <ErrorBanner message={error} />
      {notice && (
        <div className="mb-4 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-700">
          {notice}
        </div>
      )}

      <div className="mb-6 grid gap-6 lg:grid-cols-3">
        <section className="card p-5">
          <p className="label">Invite code</p>
          <p className="rounded-lg bg-slate-900 px-3 py-2 font-mono text-sm text-emerald-300">
            {org.data?.invite_code || "…"}
          </p>
          <p className="mt-2 text-xs text-slate-500">
            Share this code: anyone registering with it joins this organization as an EMPLOYEE.
          </p>
        </section>

        <form onSubmit={addMember} className="card space-y-3 p-5 lg:col-span-2">
          <p className="label">Add an existing account</p>
          <div className="flex flex-wrap gap-3">
            <input
              className="input flex-1"
              type="email"
              placeholder="user@example.com (must already have a DocuMind account)"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
            <select className="input max-w-[160px]" value={role} onChange={(e) => setRole(e.target.value)}>
              {ROLES.map((option) => (
                <option key={option} value={option}>{option}</option>
              ))}
            </select>
            <button type="submit" className="btn-primary">Add member</button>
          </div>
          <p className="text-xs text-slate-500">
            MVP limitation: a user can belong to exactly one organization; accounts already in another
            organization cannot be added.
          </p>
        </form>
      </div>

      <div className="card overflow-hidden">
        {members.loading ? (
          <LoadingBlock />
        ) : (
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-4 py-3">Member</th>
                <th className="px-4 py-3">Role</th>
                <th className="px-4 py-3">Joined</th>
                <th className="px-4 py-3">Change role</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {(members.data || []).map((member) => (
                <tr key={member.membership_id}>
                  <td className="px-4 py-3">
                    <p className="font-medium text-slate-800">{member.full_name}</p>
                    <p className="text-xs text-slate-500">{member.email}</p>
                  </td>
                  <td className="px-4 py-3"><RoleBadge role={member.role} /></td>
                  <td className="px-4 py-3 text-slate-500">{new Date(member.created_at).toLocaleDateString()}</td>
                  <td className="px-4 py-3">
                    <select
                      className="input max-w-[160px]"
                      value={member.role}
                      onChange={(e) => changeRole(member.membership_id, member.email, e.target.value)}
                    >
                      {ROLES.map((option) => (
                        <option key={option} value={option}>{option}</option>
                      ))}
                    </select>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
