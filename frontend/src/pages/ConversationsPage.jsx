import { useCallback } from "react";
import { useNavigate } from "react-router-dom";
import { chatApi } from "../services/api";
import { useAsync } from "../hooks/useAsync.js";
import { EmptyState, LoadingBlock, PageHeader } from "../components/ui.jsx";

export default function ConversationsPage() {
  const navigate = useNavigate();
  const conversations = useAsync(useCallback(() => chatApi.conversations(), []), []);

  const open = (id) => navigate(`/chat?conversation=${id}`);

  const remove = async (id) => {
    await chatApi.remove(id);
    conversations.refresh();
  };

  return (
    <div>
      <PageHeader title="Conversation history" subtitle="Your questions and DocuMind's cited answers." />
      {conversations.loading ? (
        <LoadingBlock />
      ) : (conversations.data || []).length === 0 ? (
        <EmptyState
          title="No conversations yet"
          description="Start asking questions from the chat page."
          action={
            <button className="btn-primary mt-3" onClick={() => navigate("/chat")}>
              Open chat
            </button>
          }
        />
      ) : (
        <ul className="card divide-y divide-slate-100">
          {(conversations.data || []).map((convo) => (
            <li key={convo.id} className="flex items-center justify-between gap-4 px-4 py-3">
              <div className="min-w-0">
                <p className="truncate text-sm font-medium text-slate-800">{convo.title}</p>
                <p className="text-xs text-slate-500">
                  {convo.message_count} messages · updated {new Date(convo.updated_at).toLocaleString()}
                </p>
              </div>
              <div className="flex shrink-0 gap-2">
                <button className="btn-secondary px-3 py-1 text-xs" onClick={() => open(convo.id)}>
                  Open
                </button>
                <button className="btn-danger px-3 py-1 text-xs" onClick={() => remove(convo.id)}>
                  Delete
                </button>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
