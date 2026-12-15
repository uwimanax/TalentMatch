import { useEffect, useRef, useState } from "react";
import { MessageCircle, Send, Sparkles, X } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { streamChat } from "../lib/api";
import Alert from "./Alert";
import { Spinner } from "./Loader";

const GREETING = {
  role: "assistant",
  content:
    "Hi! I can explain your job matches, match scores, skill gaps, and how to improve your profile or CV using your TalentMatch data.",
};

const STARTERS = [
  "What is my best match?",
  "How can I improve my CV?",
  "Which skills should I learn?",
];

const EMPLOYER_STARTERS = [
  "Help me create a job",
  "Draft a job posting",
  "Suggest required skills for a role",
];

function extractJobDraft(content) {
  const match = content.match(/\{[\s\S]*\}/);
  if (!match) return null;
  try {
    const draft = JSON.parse(match[0]);
    return draft?.action === "fill_job_draft" ? draft : null;
  } catch {
    return null;
  }
}

export default function ChatWidget() {
  const { user } = useAuth();
  const isEmployer = user?.role === "employer";
  const greeting = isEmployer
    ? {
        role: "assistant",
        content:
          "Hi! I can help you draft and improve a job posting, including the title, description, location, salary, deadline, job type, and required skills.",
      }
    : GREETING;
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState([greeting]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  const abortRef = useRef(null);
  const listRef = useRef(null);
  const inputRef = useRef(null);

  useEffect(() => {
    if (!user) {
      setOpen(false);
      setMessages([greeting]);
      setInput("");
      setSending(false);
      setError("");
      abortRef.current?.abort();
    }
  }, [user]);

  useEffect(() => {
    if (user) setMessages([greeting]);
  }, [user?.role]);

  useEffect(() => {
    if (!open) return;
    const node = listRef.current;
    if (node) node.scrollTop = node.scrollHeight;
  }, [messages, open, sending]);

  useEffect(() => {
    if (open) inputRef.current?.focus();
  }, [open]);

  useEffect(() => () => abortRef.current?.abort(), []);

  async function send(text = input) {
    const message = text.trim();
    if (!message || sending) return;
    let streamedContent = "";
    const history = messages.slice(-8).map(({ role, content }) => ({ role, content }));
    setError("");
    setInput("");
    setMessages((prev) => [
      ...prev,
      { role: "user", content: message },
      { role: "assistant", content: "" },
    ]);
    setSending(true);
    const controller = new AbortController();
    abortRef.current = controller;
    try {
      await streamChat(
        { message, history },
        {
          signal: controller.signal,
          onToken: (chunk) => {
            streamedContent += chunk;
            setMessages((prev) => {
              const next = [...prev];
              const last = next[next.length - 1];
              if (last?.role === "assistant") {
                next[next.length - 1] = { ...last, content: last.content + chunk };
              }
              return next;
            });
          },
          onDone: () => {
            if (!isEmployer) return;
            const draft = extractJobDraft(streamedContent);
            if (!draft) return;
            window.dispatchEvent(new CustomEvent("talentmatch:fill-job-draft", { detail: draft }));
            setMessages((prev) => {
              const next = [...prev];
              const last = next[next.length - 1];
              if (last?.role === "assistant") {
                next[next.length - 1] = {
                  ...last,
                  content: "I've prepared the job draft. The create-job form has been filled for your review.",
                };
              }
              return next;
            });
          },
        },
      );
      setMessages((prev) => {
        const next = [...prev];
        const last = next[next.length - 1];
        if (last?.role === "assistant" && !last.content.trim()) {
          next[next.length - 1] = { ...last, content: "I don't know." };
        }
        return next;
      });
    } catch (err) {
      if (err.name === "AbortError") return;
      setError(err.message || "Something went wrong. Please try again.");
      setMessages((prev) => {
        const next = [...prev];
        const last = next[next.length - 1];
        if (last?.role === "assistant" && !last.content) next.pop();
        return next;
      });
    } finally {
      setSending(false);
      abortRef.current = null;
    }
  }

  function close() {
    abortRef.current?.abort();
    setOpen(false);
  }

  if (!user) return null;

  return (
    <>
      {!open ? (
        <button
          type="button"
          onClick={() => setOpen(true)}
          className="fixed bottom-5 right-5 z-50 flex h-14 w-14 items-center justify-center rounded-full bg-neutral-900 text-white shadow-2xl transition hover:bg-black focus:outline-none focus:ring-2 focus:ring-neutral-600 focus:ring-offset-2"
          aria-label="Open TalentMatch assistant"
        >
          <MessageCircle size={24} />
        </button>
      ) : null}

      {open ? (
        <div
          className="fixed bottom-24 right-4 z-50 flex h-[30rem] max-h-[calc(100vh-8rem)] w-[calc(100vw-2rem)] max-w-sm flex-col overflow-hidden rounded-2xl border border-neutral-200 bg-white shadow-2xl animate-fade-in sm:right-6"
          role="dialog"
          aria-modal="false"
          aria-label="TalentMatch assistant"
        >
          <div className="flex items-center justify-between gap-3 border-b border-neutral-100 px-4 py-3">
            <div className="flex items-center gap-2.5">
              <span className="flex h-8 w-8 items-center justify-center rounded-full bg-neutral-900 text-white">
                <Sparkles size={16} />
              </span>
              <div>
                <p className="text-sm font-semibold text-neutral-900">TalentMatch Assistant</p>
                <p className="text-xs text-neutral-500">
                  {isEmployer ? "Job posting assistant" : "Job matches & profile help"}
                </p>
              </div>
            </div>
            <button type="button" onClick={close} className="btn-ghost !p-2" aria-label="Close chat">
              <X size={18} />
            </button>
          </div>

          <div ref={listRef} className="flex-1 space-y-3 overflow-y-auto bg-neutral-50 px-4 py-4">
            {messages.map((message, index) => {
              const pending =
                sending &&
                index === messages.length - 1 &&
                message.role === "assistant" &&
                !message.content;
              return (
                <div
                  key={index}
                  className={`max-w-[85%] whitespace-pre-line rounded-2xl px-3.5 py-2.5 text-sm leading-relaxed ${
                    message.role === "user"
                      ? "ml-auto bg-neutral-900 text-white"
                      : "border border-neutral-200 bg-white text-neutral-700"
                  }`}
                >
                  {pending ? (
                    <span className="flex items-center gap-2 text-neutral-500">
                      <Spinner size={14} /> Thinking…
                    </span>
                  ) : (
                    message.content
                  )}
                </div>
              );
            })}
          </div>

          {messages.length === 1 ? (
            <div className="flex flex-wrap gap-2 border-t border-neutral-100 px-4 py-3">
              {(isEmployer ? EMPLOYER_STARTERS : STARTERS).map((starter) => (
                <button
                  key={starter}
                  type="button"
                  onClick={() => send(starter)}
                  className="chip border border-neutral-200 bg-white text-neutral-600 hover:bg-neutral-50"
                >
                  {starter}
                </button>
              ))}
            </div>
          ) : null}

          {error ? (
            <div className="border-t border-neutral-100 px-4 py-3">
              <Alert variant="error" onClose={() => setError("")}>
                {error}
              </Alert>
            </div>
          ) : null}

          <form
            onSubmit={(event) => {
              event.preventDefault();
              send();
            }}
            className="flex items-center gap-2 border-t border-neutral-100 px-3 py-3"
          >
            <input
              ref={inputRef}
              value={input}
              onChange={(event) => setInput(event.target.value)}
              maxLength={2000}
              placeholder={
                isEmployer
                  ? "Ask for help creating or improving a job…"
                  : "Ask about matches, scores, or your CV…"
              }
              className="input !py-2"
              aria-label="Chat message"
            />
            <button
              type="submit"
              disabled={!input.trim() || sending}
              className="btn-primary !h-10 !w-10 !p-0"
              aria-label="Send message"
            >
              {sending ? <Spinner size={16} /> : <Send size={16} />}
            </button>
          </form>
        </div>
      ) : null}
    </>
  );
}
