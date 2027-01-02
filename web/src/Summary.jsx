import { useEffect, useRef, useState } from "react";
import { api } from "./api.js";
import { direction } from "./i18n.js";
import { Coordinates, formatTime } from "./Position.jsx";

// Bilan à montrer aux secours. Le serveur donne les choix et les réponses ; la position, la
// conscience et ce qui s'est passé sont ajoutés ici et ne quittent pas le téléphone.
export function Summary({ sessionId, language, location, landmark, notes, onNotes, onClose, t }) {
  const [data, setData] = useState(null);
  const [failed, setFailed] = useState(false);
  const title = useRef(null);

  useEffect(() => {
    title.current.focus();
    title.current.scrollIntoView({ block: "start" });
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort("timeout"), 10000);
    let active = true;
    setFailed(false);
    api("/api/summary", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ session_id: sessionId, language }),
      signal: controller.signal,
    })
      .then((response) => (response.ok ? response.json() : Promise.reject()))
      .then((summary) => active && setData(summary))
      .catch(() => active && setFailed(true))
      .finally(() => clearTimeout(timer));
    return () => {
      active = false;
      controller.abort();
    };
  }, [sessionId, language]);

  const time = (date) => <bdi dir="ltr">{formatTime(date)}</bdi>;
  const breathing = notes.breathing || data?.breathing?.id || "";

  return (
    <section className="card summary" aria-label={t.summary}>
      <h2 ref={title} tabIndex={-1}>{t.summary}</h2>
      {failed && <p className="alert" role="alert">{t.noSummary}</p>}
      <dl>
        <dt>{t.start}</dt>
        <dd>{data ? time(data.started_at) : "—"}</dd>
        <dt>{t.situation}</dt>
        <dd>{!data ? "—" : data.situation ? <>{data.situation.label} · {time(data.situation.time)}</> : t.unknown}</dd>
        <dt>{t.position}</dt>
        <dd>
          {location.position && <Coordinates position={location.position} t={t} />}
          {landmark && <p dir="auto">{landmark}</p>}
          {!location.position && !landmark && t.unknown}
        </dd>
        <dt><label htmlFor="consciousness">{t.consciousness}</label></dt>
        <dd>
          <select id="consciousness" value={notes.consciousness}
            onChange={(event) => onNotes({ ...notes, consciousness: event.target.value })}>
            <option value="">{t.unknown}</option>
            <option value="yes">{t.conscious}</option>
            <option value="no">{t.unconscious}</option>
          </select>
        </dd>
        <dt><label htmlFor="breathing">{t.breathing}</label></dt>
        <dd>
          <select id="breathing" value={breathing}
            onChange={(event) => onNotes({ ...notes, breathing: event.target.value })}>
            <option value="" disabled={Boolean(data?.breathing)}>{t.unknown}</option>
            <option value="respire">{t.breathes}</option>
            <option value="ne_respire_pas">{t.notBreathing}</option>
          </select>
          {!notes.breathing && data?.breathing && <small>{time(data.breathing.time)}</small>}
        </dd>
        <dt><label htmlFor="mechanism">{t.mechanism}</label></dt>
        <dd>
          <textarea id="mechanism" dir="auto" rows={2} maxLength={500} value={notes.mechanism}
            onChange={(event) => onNotes({ ...notes, mechanism: event.target.value })} />
        </dd>
      </dl>
      {data?.steps.length > 0 && (
        <>
          <h3>{t.steps}</h3>
          <ol>
            {data.steps.map((step, index) => (
              <li key={index}>
                {time(step.time)} · {step.situation}
                <p lang={step.language} dir={direction(step.language)}>{step.text}</p>
                {step.question && <p lang={step.language} dir={direction(step.language)}>{step.question}</p>}
                <b>{step.answer}</b>
              </li>
            ))}
          </ol>
        </>
      )}
      <small>{t.summaryNote}{data && <> {time(data.generated_at)}</>}</small>
      <button type="button" className="secondary" onClick={onClose}>{t.close}</button>
    </section>
  );
}
