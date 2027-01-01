import { useEffect, useState } from "react";

// La position reste sur le téléphone : elle n'est envoyée ni à l'API, ni à un service de carte.
export function usePosition() {
  const [position, setPosition] = useState(null);
  const [state, setState] = useState("idle"); // idle, searching, found ou failed

  function locate() {
    if (!navigator.geolocation) {
      setState("failed");
      return;
    }
    setState("searching");
    navigator.geolocation.getCurrentPosition(
      ({ coords, timestamp }) => {
        setPosition({
          text: `${coords.latitude.toFixed(5)}, ${coords.longitude.toFixed(5)}`,
          accuracy: Math.round(coords.accuracy),
          time: new Date(timestamp),
        });
        setState("found");
      },
      () => setState("failed"),
      { enableHighAccuracy: true, timeout: 20000, maximumAge: 0 },
    );
  }
  // Le navigateur demande l'autorisation à l'ouverture, comme prévu dans le rapport.
  useEffect(locate, []);

  return { position, state, locate };
}

export function formatTime(date) {
  return new Date(date).toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" });
}

export function Coordinates({ position, t }) {
  return (
    <>
      <strong className="coordinates" dir="ltr">{position.text}</strong>
      <small>{t.accuracy} <bdi dir="ltr">± {position.accuracy} m</bdi> · <bdi dir="ltr">{formatTime(position.time)}</bdi></small>
    </>
  );
}

export function Position({ location, landmark, onLandmark, t }) {
  const { position, state, locate } = location;
  return (
    <section className="card" aria-label={t.position}>
      <h2>{t.position}</h2>
      <div aria-live="polite">
        {position && <Coordinates position={position} t={t} />}
        {state === "searching" && <p>{t.searching}</p>}
        {state === "failed" && <p>{position ? t.oldPosition : t.noPosition}</p>}
      </div>
      <label htmlFor="landmark">{t.landmark}</label>
      <input id="landmark" dir="auto" maxLength={200} autoComplete="off" value={landmark}
        onChange={(event) => onLandmark(event.target.value)} />
      <button type="button" className="secondary" disabled={state === "searching"} onClick={locate}>
        {t.locate}
      </button>
    </section>
  );
}
