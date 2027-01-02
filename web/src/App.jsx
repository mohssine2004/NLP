import { useEffect, useRef, useState } from "react";
import { api } from "./api.js";
import { TEXTS, direction } from "./i18n.js";
import { Position, usePosition } from "./Position.jsx";
import { Summary } from "./Summary.jsx";
import { useMicrophone, useSpeaker } from "./voice.js";

const EMERGENCY_NUMBERS = [
  { number: "141", service: "SAMU" },
  { number: "15", service: "Protection civile" },
];

export default function App() {
  const [language, setLanguage] = useState("fr");
  const [draft, setDraft] = useState("");
  const [sent, setSent] = useState("");
  const [reply, setReply] = useState(null);
  const [step, setStep] = useState(null);
  const [pending, setPending] = useState(false);
  const [failure, setFailure] = useState(null);
  const [offline, setOffline] = useState(!navigator.onLine);
  const [readAloud, setReadAloud] = useState(true);
  const [voiceNote, setVoiceNote] = useState(null);
  const [landmark, setLandmark] = useState("");
  const [notes, setNotes] = useState({ consciousness: "", breathing: "", mechanism: "" });
  const [summaryOpen, setSummaryOpen] = useState(false);
  const location = usePosition();
  const result = useRef(null);
  const field = useRef(null);
  const t = TEXTS[language];

  const speaker = useSpeaker(setVoiceNote);
  const microphone = useMicrophone({ language, onText: receiveSpeech, onProblem: setVoiceNote });

  useEffect(() => {
    document.documentElement.lang = language;
    document.documentElement.dir = direction(language);
  }, [language]);

  useEffect(() => {
    const update = () => setOffline(!navigator.onLine);
    window.addEventListener("online", update);
    window.addEventListener("offline", update);
    return () => {
      window.removeEventListener("online", update);
      window.removeEventListener("offline", update);
    };
  }, []);

  const wasPending = useRef(false);
  useEffect(() => {
    if (wasPending.current && !pending) {
      result.current.focus();
      result.current.scrollIntoView({ block: "start" });
    }
    wasPending.current = pending;
  }, [pending]);

  // Pendant une étape, une réponse mal transcrite ferait avancer vers la mauvaise consigne : le
  // témoin vérifie le texte. Sinon il est envoyé, et l'API demande de confirmer la situation.
  function receiveSpeech(text) {
    if (step) {
      setDraft(text);
      setVoiceNote("check");
      field.current.focus();
    } else {
      send({ message: text }, text);
    }
  }

  async function send(input, label) {
    if (pending) return;
    microphone.cancel();
    speaker.stop();
    setVoiceNote(null);
    setSummaryOpen(false);
    setPending(true);
    setFailure(null);
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 10000);
    try {
      const response = await api("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...input, language, session_id: reply?.session_id, step_id: step?.source.step_id, sheet_id: step?.source.sheet_id }),
        signal: controller.signal,
      });
      if (!response.ok) throw new Error();
      const data = await response.json();
      if (!data?.session_id || typeof data.text !== "string" || !Array.isArray(data.choices)
        || (data.kind === "instruction" && !data.source)) {
        throw new Error();
      }
      if (data.kind === "instruction") {
        setStep(data);
      } else if (input.choice_id === "autre_situation" || data.kind !== "question" || data.session_id !== reply?.session_id) {
        setStep(null);
      }
      setReply(data);
      setSent(label);
      if (input.message) setDraft("");
      if (readAloud) speaker.play(data.session_id);
    } catch {
      setFailure({ input, label, timeout: controller.signal.aborted });
    } finally {
      clearTimeout(timer);
      setPending(false);
    }
  }

  return (
    <>
      <header aria-label={t.numbers}>
        {EMERGENCY_NUMBERS.map(({ number, service }) => (
          <a key={number} href={`tel:${number}`}>
            <strong dir="ltr">{number}</strong>
            <span>{service}</span>
          </a>
        ))}
      </header>
      <main>
        <h1>{t.title}</h1>
        <p className="notice">{t.notice}</p>
        <p role="status">
          {offline ? t.offline : pending && t.sending}
        </p>
        <section ref={result} tabIndex={-1} aria-label={t.conversation} aria-live="polite">
          {reply?.alert && <p className="alert" lang={reply.language} dir={direction(reply.language)}>{reply.alert}</p>}
          {failure && (
            <div className="alert">
              <p>{failure.timeout ? t.timeout : t.failure}</p>
              <button onClick={() => send(failure.input, failure.label)}>{t.retry}</button>
            </div>
          )}
          {sent && <p className="sent">{t.you} · <bdi>{sent}</bdi></p>}
          {step && (
            <article>
              <p lang={step.language} dir={direction(step.language)}>{step.text}</p>
              <small>{step.source.source} · version {step.source.sheet_version}</small>
            </article>
          )}
          {reply && (
            <div lang={reply.language} dir={direction(reply.language)}>
              {reply.kind !== "instruction" && <p>{reply.text}</p>}
              {step?.question && (
                <p className="question" lang={step.language} dir={direction(step.language)}>{step.question}</p>
              )}
              <div className="choices">
                {reply.choices.map(({ id, label }) => (
                  <button key={id} disabled={pending} onClick={() => send({ choice_id: id }, label)}>
                    {label}
                  </button>
                ))}
              </div>
            </div>
          )}
          {reply && (
            <button className="secondary" disabled={pending} onClick={() => {
              setVoiceNote(null);
              speaker.play(reply.session_id);
            }}>{t.listen}</button>
          )}
        </section>
        {reply && !summaryOpen && (
          <button className="secondary open-summary" disabled={pending} onClick={() => {
            speaker.stop();
            setSummaryOpen(true);
          }}>{t.openSummary}</button>
        )}
        {reply && summaryOpen && (
          <Summary sessionId={reply.session_id} language={language} location={location}
            landmark={landmark} notes={notes} onNotes={setNotes}
            onClose={() => setSummaryOpen(false)} t={t} />
        )}
        <form onSubmit={(event) => {
          event.preventDefault();
          if (draft.trim()) send({ message: draft }, draft);
        }}>
          {microphone.supported && (
            <button type="button" className={microphone.state === "recording" ? "recording" : ""}
              disabled={pending || microphone.state === "transcribing"} onClick={() => {
                if (microphone.state === "recording") {
                  microphone.stop();
                } else {
                  speaker.stop();
                  setVoiceNote(null);
                  microphone.start();
                }
              }}>
              {microphone.state === "recording" ? t.stop : t.speak}
            </button>
          )}
          <p role="status" className="voice">
            {microphone.state === "recording" ? t.listening
              : microphone.state === "transcribing" ? t.transcribing : voiceNote && t[voiceNote]}
          </p>
          <label>{t.language}
            <select value={language} disabled={pending} onChange={(event) => {
              microphone.cancel();
              setVoiceNote(null);
              setLanguage(event.target.value);
              setFailure(null);
            }}>
              <option value="fr">Français</option>
              <option value="ar">العربية</option>
              <option value="ary">الدارجة</option>
            </select>
          </label>
          <label htmlFor="message">{t.describe}</label>
          <input id="message" ref={field} dir="auto" maxLength={1000} required value={draft}
            disabled={pending} onChange={(event) => {
              setDraft(event.target.value);
              setFailure(null);
            }} />
          <button disabled={pending || !draft.trim()}>{t.send}</button>
          <label>{t.readAloud}
            <input type="checkbox" checked={readAloud} onChange={(event) => {
              setReadAloud(event.target.checked);
              if (!event.target.checked) speaker.stop();
            }} />
          </label>
        </form>
        <Position location={location} landmark={landmark} onLandmark={setLandmark} t={t} />
      </main>
    </>
  );
}
