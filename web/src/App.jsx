import { useEffect, useRef, useState } from "react";

const EMERGENCY_NUMBERS = [
  { number: "141", service: "SAMU" },
  { number: "15", service: "Protection civile" },
];

function direction(language) {
  return language === "fr" ? "ltr" : "rtl";
}

export default function App() {
  const [language, setLanguage] = useState("fr");
  const [draft, setDraft] = useState("");
  const [sent, setSent] = useState("");
  const [reply, setReply] = useState(null);
  const [step, setStep] = useState(null);
  const [pending, setPending] = useState(false);
  const [failure, setFailure] = useState(null);
  const [offline, setOffline] = useState(!navigator.onLine);
  const result = useRef(null);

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

  async function send(input, label) {
    if (pending) return;
    setPending(true);
    setFailure(null);
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 10000);
    try {
      const response = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...input, language, session_id: reply?.session_id, step_id: step?.source.step_id }),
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
    } catch {
      setFailure({ input, label, timeout: controller.signal.aborted });
    } finally {
      clearTimeout(timer);
      setPending(false);
    }
  }

  return (
    <>
      <header aria-label="Numéros d’urgence">
        {EMERGENCY_NUMBERS.map(({ number, service }) => (
          <a key={number} href={`tel:${number}`}>
            <strong dir="ltr">{number}</strong>
            <span>{service}</span>
          </a>
        ))}
      </header>
      <main>
        <h1>Premiers secours</h1>
        <p className="notice">Démonstration · Ne pas utiliser en situation réelle.</p>
        <p role="status">
          {offline ? "Hors ligne. Les numéros restent accessibles." : pending && "Envoi en cours…"}
        </p>
        <section ref={result} tabIndex={-1} aria-label="Conversation" aria-live="polite">
          {reply?.alert && <p className="alert" lang={reply.language} dir={direction(reply.language)}>{reply.alert}</p>}
          {failure && (
            <div className="alert">
              <p>{failure.timeout ? "Aucune réponse après 10 secondes." : "Envoi impossible. Vérifiez votre connexion ou réessayez plus tard."}</p>
              <button onClick={() => send(failure.input, failure.label)}>Réessayer</button>
            </div>
          )}
          {sent && <p className="sent">Vous · <bdi>{sent}</bdi></p>}
          {step && (
            <article>
              <p lang={step.language} dir={direction(step.language)}>{step.text}</p>
              <small>{step.source.source} · version {step.source.sheet_version}</small>
            </article>
          )}
          {reply && (
            <div lang={reply.language} dir={direction(reply.language)}>
              {reply.kind !== "instruction" && <p>{reply.text}</p>}
              <div className="choices">
                {reply.choices.map(({ id, label }) => (
                  <button key={id} disabled={pending} onClick={() => send({ choice_id: id }, label)}>
                    {label}
                  </button>
                ))}
              </div>
            </div>
          )}
        </section>
        <form onSubmit={(event) => {
          event.preventDefault();
          if (draft.trim()) send({ message: draft }, draft);
        }}>
          {/* TODO : faire traduire l’interface par une personne. */}
          <label>Langue
            <select value={language} disabled={pending} onChange={(event) => {
              setLanguage(event.target.value);
              setFailure(null);
            }}>
              <option value="fr">Français</option>
              <option value="ar">Arabe</option>
              <option value="ary">Darija</option>
            </select>
          </label>
          <label htmlFor="message">Décrivez la situation</label>
          <input id="message" dir="auto" maxLength={1000} required value={draft}
            disabled={pending} onChange={(event) => {
              setDraft(event.target.value);
              setFailure(null);
            }} />
          <button disabled={pending || !draft.trim()}>Envoyer</button>
        </form>
      </main>
    </>
  );
}
