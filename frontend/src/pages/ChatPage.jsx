import { useCallback, useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { apiError, chatApi, metaApi } from "../services/api";
import { useAsync } from "../hooks/useAsync.js";
import CitationList from "../components/CitationList.jsx";
import { InfoBanner, Spinner } from "../components/ui.jsx";

const EXAMPLES = [
  "What is our vacation policy?",
  "How many remote days are allowed per week?",
  "Summarize the onboarding checklist.",
];

function MessageBubble({ message }) {
  const isUser = message.role === "user";
  return (
    <div className={`flex ${isUser ? "justify-end" : "justify-start"}`}>
      <div className={`max-w-[75%] rounded-2xl px-4 py-3 text-sm ${isUser ? "bg-indigo-600 text-white" : "border border-slate-200 bg-white text-slate-800"}`}>
        <p className="whitespace-pre-wrap">{message.content}</p>
        {!isUser && <CitationList citations={message.citations} />}
      </div>
    </div>
  );
}

export default function ChatPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [conversationId, setConversationId] = useState(searchParams.get("conversation") || null);
  const [messages, setMessages] = useState([]);
  const [question, setQuestion] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [history, setHistory] = useState([]);
  const bottomRef = useRef(null);

  const conversations = useAsync(useCallback(() => chatApi.conversations(), []), []);
  const config = useAsync(useCallback(() => metaApi.config(), []), []);

  useEffect(() => {
    setHistory(conversations.data || []);
  }, [conversations.data]);

  useEffect(() => {
    if (!conversationId) {
      setMessages([]);
      return;
    }
    chatApi
      .conversation(conversationId)
      .then((detail) => setMessages(detail.messages || []))
      .catch((err) => setError(apiError(err)));
  }, [conversationId]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, busy]);

  const loadHistory = async () => {
    try {
      setHistory(await chatApi.conversations());
    } catch {
      /* history refresh is non-critical */
    }
  };

  const ask = async (text) => {
    const trimmed = (text ?? question).trim();
    if (!trimmed || busy) return;
    setBusy(true);
    setError(null);
    setMessages((prev) => [...prev, { role: "user", content: trimmed }]);
    setQuestion("");
    try {
      const response = await chatApi.ask({
        question: trimmed,
        conversation_id: conversationId || undefined,
      });
      setConversationId(response.conversation_id);
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: response.answer, citations: response.citations },
      ]);
      loadHistory();
    } catch (err) {
      setError(apiError(err));
    } finally {
      setBusy(false);
    }
  };

  const newConversation = () => {
    setConversationId(null);
    setMessages([]);
    setSearchParams({});
  };

  const openConversation = (id) => {
    setConversationId(id);
    setSearchParams({ conversation: id });
  };

  const removeConversation = async (id) => {
    try {
      await chatApi.remove(id);
      if (id === conversationId) newConversation();
      loadHistory();
    } catch (err) {
      setError(apiError(err));
    }
  };

  const ai = config.data?.ai;

  return (
    <div className="flex h-[calc(100vh-4rem)] gap-6">
      <aside className="hidden w-64 shrink-0 flex-col card p-3 lg:flex">
        <button className="btn-primary mb-3" onClick={newConversation}>+ New conversation</button>
        <p className="px-2 pb-1 text-xs font-semibold uppercase tracking-wide text-slate-400">History</p>
        <div className="flex-1 space-y-1 overflow-y-auto">
          {history.length === 0 && (
            <p className="px-2 py-3 text-xs text-slate-400">No conversations yet.</p>
          )}
          {history.map((convo) => (
            <div
              key={convo.id}
              className={`group flex items-center justify-between gap-1 rounded-lg px-2 py-1.5 text-xs ${
                convo.id === conversationId ? "bg-indigo-50 text-indigo-800" : "hover:bg-slate-50"
              }`}
            >
              <button className="min-w-0 flex-1 truncate text-left" onClick={() => openConversation(convo.id)} title={convo.title}>
                {convo.title}
              </button>
              <button
                className="opacity-0 transition group-hover:opacity-100 text-slate-400 hover:text-red-500"
                onClick={() => removeConversation(convo.id)}
                aria-label="Delete conversation"
              >
                ✕
              </button>
            </div>
          ))}
        </div>
      </aside>

      <section className="flex min-w-0 flex-1 flex-col card">
        {ai && !ai.llm_configured && (
          <InfoBanner message="AI answer generation is not configured. DocuMind will still retrieve and cite the permitted document excerpts it finds." />
        )}
        {error && (
          <div className="m-3 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{error}</div>
        )}

        <div className="flex-1 space-y-4 overflow-y-auto p-4">
          {messages.length === 0 && !busy && (
            <div className="flex h-full flex-col items-center justify-center gap-3 text-center">
              <p className="text-lg font-semibold text-slate-700">Ask DocuMind about your documents</p>
              <p className="max-w-md text-sm text-slate-500">
                Answers are grounded only in the PDFs you have permission to read, with citations to
                the source page.
              </p>
              <div className="mt-2 flex flex-wrap justify-center gap-2">
                {EXAMPLES.map((example) => (
                  <button key={example} className="btn-secondary px-3 py-1.5 text-xs" onClick={() => ask(example)}>
                    {example}
                  </button>
                ))}
              </div>
            </div>
          )}
          {messages.map((message, index) => (
            <MessageBubble key={index} message={message} />
          ))}
          {busy && (
            <div className="flex items-center gap-2 text-sm text-slate-500">
              <Spinner /> Retrieving permitted context and generating an answer…
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        <form
          className="border-t border-slate-200 p-3"
          onSubmit={(event) => {
            event.preventDefault();
            ask();
          }}
        >
          <div className="flex gap-2">
            <input
              className="input"
              placeholder="Type your question…"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              disabled={busy}
            />
            <button type="submit" className="btn-primary" disabled={busy || !question.trim()}>
              Ask
            </button>
          </div>
        </form>
      </section>
    </div>
  );
}
