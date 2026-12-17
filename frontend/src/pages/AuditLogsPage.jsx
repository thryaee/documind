import { useCallback, useState } from "react";
import { auditApi } from "../services/api";
import { useAsync } from "../hooks/useAsync.js";
import { EmptyState, LoadingBlock, PageHeader } from "../components/ui.jsx";

export default function AuditLogsPage() {
  const [eventType, setEventType] = useState("");
  const logs = useAsync(
    useCallback(
      () => auditApi.list({ event_type: eventType || undefined, limit: 200 }),
      [eventType]
    ),
    [eventType]
  );

  const EVENTS = [
    "",
    "user.login",
    "user.register",
    "organization.created",
    "document.upload",
    "document.delete",
    "document.view",
    "document.process_failed",
    "document.permission_update",
    "member.added",
    "member.role_changed",
    "chat.question",
  ];

  return (
    <div>
      <PageHeader
        title="Audit logs"
        subtitle="Security-relevant activity recorded for your organization."
      />
      <div className="mb-4 flex flex-wrap gap-3">
        <select className="input max-w-xs" value={eventType} onChange={(e) => setEventType(e.target.value)}>
          {EVENTS.map((event) => (
            <option key={event} value={event}>{event || "All event types"}</option>
          ))}
        </select>
        <button className="btn-secondary" onClick={() => logs.refresh()}>Refresh</button>
      </div>

      <div className="card overflow-hidden">
        {logs.loading ? (
          <LoadingBlock />
        ) : (logs.data || []).length === 0 ? (
          <EmptyState title="No audit events" description="Activity will appear here as your team uses DocuMind." />
        ) : (
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-4 py-3">When</th>
                <th className="px-4 py-3">Event</th>
                <th className="px-4 py-3">Actor</th>
                <th className="px-4 py-3">Resource</th>
                <th className="px-4 py-3">Detail</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {(logs.data || []).map((entry) => (
                <tr key={entry.id}>
                  <td className="whitespace-nowrap px-4 py-3 text-slate-500">
                    {new Date(entry.created_at).toLocaleString()}
                  </td>
                  <td className="px-4 py-3 font-medium text-slate-800">{entry.event_type}</td>
                  <td className="px-4 py-3 text-slate-600">{entry.user_email || "—"}</td>
                  <td className="px-4 py-3 text-xs text-slate-500">
                    {entry.resource_type ? `${entry.resource_type}:${entry.resource_id?.slice(0, 8)}` : "—"}
                  </td>
                  <td className="max-w-[280px] truncate px-4 py-3 text-slate-500" title={entry.detail || ""}>
                    {entry.detail || "—"}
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
