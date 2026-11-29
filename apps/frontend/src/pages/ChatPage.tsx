import {
  Bot,
  MessageSquare,
  Plus,
  Send,
  Sparkles,
  Trash2,
} from "lucide-react";
import {
  useEffect,
  useRef,
  useState,
  type FormEvent,
  type KeyboardEvent,
} from "react";

import {
  Alert,
  Badge,
  Button,
  Card,
  PageHeader,
  Textarea,
} from "../components/ui";
import { api, errorMessage } from "../lib/api";
import { formatDateTime } from "../lib/format";
import type {
  ChatMessageEntry,
  ConversationSummary,
} from "../types";

const suggestions = [
  "What is the weather in Lisbon today?",
  "How is the weather in São Paulo right now?",
  "Summarize my most recent route analysis.",
  "Which of my analyses had moderate weather disruption?",
];

function formatTime(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return "";
  }
  return new Intl.DateTimeFormat(undefined, { hour: "2-digit", minute: "2-digit" }).format(date);
}

export function ChatPage() {
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [activeId, setActiveId] = useState<number | null>(null);
  const [messages, setMessages] = useState<ChatMessageEntry[]>([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [toolsUsed, setToolsUsed] = useState<string[]>([]);
  const endRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    api
      .listConversations()
      .then(async (list) => {
        if (!active) return;
        setConversations(list);
        if (list.length === 0) return;
        const detail = await api.getConversation(list[0].id);
        if (active) {
          setActiveId(list[0].id);
          setMessages(detail.messages);
        }
      })
      .catch((err) => {
        if (active) setError(errorMessage(err));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (messages.length > 0) {
      endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
    }
  }, [messages, sending, toolsUsed]);

  const openConversation = async (id: number) => {
    setError(null);
    setToolsUsed([]);
    try {
      const detail = await api.getConversation(id);
      setActiveId(id);
      setMessages(detail.messages);
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  const startNewChat = () => {
    setActiveId(null);
    setMessages([]);
    setToolsUsed([]);
    setError(null);
    setInput("");
  };

  const handleDelete = async (id: number) => {
    if (!window.confirm("Delete this conversation and all of its messages?")) {
      return;
    }
    try {
      await api.deleteConversation(id);
      const list = await api.listConversations();
      setConversations(list);
      if (activeId === id) {
        startNewChat();
      }
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  const handleSend = async () => {
    const text = input.trim();
    if (!text || sending) {
      return;
    }

    // Show the user's message immediately; the temporary entry is replaced by
    // the persisted conversation once the assistant responds.
    const pendingId = -Date.now();
    const pendingMessage: ChatMessageEntry = {
      id: pendingId,
      role: "user",
      content: text,
      created_at: new Date().toISOString(),
    };

    setInput("");
    setMessages((current) => [...current, pendingMessage]);
    setSending(true);
    setError(null);
    setToolsUsed([]);

    try {
      const response = await api.sendChat({
        message: text,
        conversation_id: activeId ?? undefined,
      });
      const [detail, list] = await Promise.all([
        api.getConversation(response.conversation_id),
        api.listConversations(),
      ]);
      setActiveId(response.conversation_id);
      setMessages(detail.messages);
      setConversations(list);
      setToolsUsed(response.tools_used);
    } catch (err) {
      setMessages((current) => current.filter((message) => message.id !== pendingId));
      setInput(text);
      setError(errorMessage(err));
    } finally {
      setSending(false);
    }
  };

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    void handleSend();
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      void handleSend();
    }
  };

  return (
    <>
      <PageHeader
        title="AI travel assistant"
        description="Ask about the weather in a specific place or about your saved analyses."
        actions={<Badge tone="violet">Optional service</Badge>}
      />

      {error && <Alert tone="error" title="Chat error">{error}</Alert>}

      <div className="grid h-[calc(100vh-13rem)] min-h-[540px] gap-4 lg:grid-cols-[280px_minmax(0,1fr)]">
        <Card className="flex min-h-0 flex-col overflow-hidden">
          <div className="border-b border-slate-100 p-3">
            <Button variant="secondary" size="sm" onClick={startNewChat} className="w-full">
              <Plus className="h-4 w-4" />
              New conversation
            </Button>
          </div>
          <div className="scrollbar-slim flex-1 space-y-1 overflow-y-auto p-3">
            {loading && <p className="p-2 text-xs text-slate-400">Loading conversations…</p>}
            {!loading && conversations.length === 0 && (
              <p className="p-2 text-xs leading-relaxed text-slate-400">
                No conversations yet. Start one to see it here.
              </p>
            )}
            {conversations.map((conversation) => (
              <div
                key={conversation.id}
                className={`group flex items-center gap-1 rounded-xl transition ${
                  activeId === conversation.id ? "bg-emerald-50" : "hover:bg-slate-50"
                }`}
              >
                <button
                  type="button"
                  onClick={() => void openConversation(conversation.id)}
                  className="min-w-0 flex-1 px-3 py-2.5 text-left"
                >
                  <p
                    className={`truncate text-sm font-medium ${
                      activeId === conversation.id ? "text-emerald-800" : "text-slate-800"
                    }`}
                  >
                    Conversation #{conversation.id}
                  </p>
                  <p className="mt-0.5 truncate text-[11px] text-slate-500">
                    {conversation.message_count} messages · {formatDateTime(conversation.updated_at)}
                  </p>
                </button>
                <button
                  type="button"
                  aria-label={`Delete conversation ${conversation.id}`}
                  title="Delete conversation"
                  onClick={() => void handleDelete(conversation.id)}
                  className="mr-2 rounded-lg p-1.5 text-slate-400 opacity-0 transition hover:bg-rose-100 hover:text-rose-600 focus:opacity-100 group-hover:opacity-100"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            ))}
          </div>
        </Card>

        <Card className="flex min-h-0 flex-col overflow-hidden">
          <div className="scrollbar-slim flex-1 overflow-y-auto p-4 sm:p-6">
            {messages.length === 0 && !sending && (
              <div className="flex h-full flex-col items-center justify-center text-center">
                <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-violet-50 text-violet-600">
                  <Sparkles className="h-7 w-7" />
                </div>
                <h2 className="text-lg font-bold text-slate-900">Ask about weather in a place</h2>
                <p className="mt-2 max-w-md text-sm leading-relaxed text-slate-500">
                  The assistant looks up current weather for named places and can read your saved
                  analyses. For a route analysis, use Analyze route.
                </p>
                <div className="mt-6 grid w-full max-w-2xl gap-2 sm:grid-cols-2">
                  {suggestions.map((suggestion) => (
                    <button
                      key={suggestion}
                      type="button"
                      onClick={() => setInput(suggestion)}
                      className="rounded-xl border border-slate-200 bg-white px-4 py-3 text-left text-xs leading-relaxed text-slate-600 transition hover:border-emerald-300 hover:bg-emerald-50/50"
                    >
                      {suggestion}
                    </button>
                  ))}
                </div>
                <p className="mt-6 max-w-md text-xs leading-relaxed text-slate-400">
                  Chat is optional. If the model provider is unavailable, route analysis keeps
                  working normally.
                </p>
              </div>
            )}

            {messages.map((message, index) => {
              const isUser = message.role === "user";
              const showTools =
                !isUser && index === messages.length - 1 && toolsUsed.length > 0;
              return (
                <div
                  key={message.id}
                  className={`mb-5 flex ${isUser ? "justify-end" : "justify-start"}`}
                >
                  <div className="max-w-[88%] sm:max-w-[75%]">
                    <div
                      className={`mb-1.5 flex items-center gap-2 text-[11px] font-medium ${
                        isUser ? "justify-end text-slate-400" : "text-slate-400"
                      }`}
                    >
                      {!isUser && <Bot className="h-3.5 w-3.5" />}
                      {isUser ? "You" : "Assistant"}
                      <span className="font-normal">{formatTime(message.created_at)}</span>
                    </div>
                    <div
                      className={`whitespace-pre-wrap rounded-2xl px-4 py-3 text-sm leading-relaxed shadow-sm ${
                        isUser
                          ? "rounded-br-md bg-emerald-600 text-white"
                          : "rounded-bl-md bg-slate-100 text-slate-800"
                      }`}
                    >
                      {message.content}
                    </div>
                    {showTools && (
                      <div className="mt-2 flex flex-wrap items-center gap-1.5">
                        {toolsUsed.map((tool) => (
                          <Badge key={tool} tone="violet">
                            {tool}
                          </Badge>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              );
            })}

            {sending && (
              <div className="mb-5 flex justify-start">
                <div className="flex items-center gap-2 rounded-2xl rounded-bl-md bg-slate-100 px-4 py-3 text-sm text-slate-500">
                  <MessageSquare className="h-4 w-4 animate-pulse" />
                  Assistant is thinking…
                </div>
              </div>
            )}
            <div ref={endRef} />
          </div>

          <form
            onSubmit={handleSubmit}
            className="flex items-end gap-2 border-t border-slate-100 bg-white p-3 sm:p-4"
          >
            <Textarea
              rows={1}
              value={input}
              onChange={(event) => setInput(event.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="Ask about routes, weather or your history…"
              className="max-h-36 min-h-[44px] flex-1"
            />
            <Button type="submit" loading={sending} disabled={!input.trim()} className="h-[44px] w-[44px] p-0">
              <Send className="h-4 w-4" />
              <span className="sr-only">Send message</span>
            </Button>
          </form>
        </Card>
      </div>
    </>
  );
}
