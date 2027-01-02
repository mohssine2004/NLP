import { useEffect, useRef, useState } from "react";
import { api } from "./api.js";

const MAX_RECORDING = 20000;
const TIMEOUT = 20000;

// Micro : idle, recording ou transcribing. Le texte obtenu est remis à onText.
export function useMicrophone({ language, onText, onProblem }) {
  const [state, setState] = useState("idle");
  const current = useRef(null);
  const callbacks = useRef({});
  callbacks.current = { onText, onProblem };

  // Abandonne l'enregistrement ou la transcription en cours, sans rien envoyer.
  function cancel() {
    const job = current.current;
    current.current = null;
    if (!job) return;
    job.release();
    job.controller.abort();
    setState("idle");
  }
  useEffect(() => cancel, []);

  async function start() {
    cancel();
    const job = { controller: new AbortController(), release: () => {} };
    current.current = job;
    const active = () => current.current === job;
    const fail = (problem) => {
      if (!active()) return;
      cancel();
      callbacks.current.onProblem(problem);
    };
    setState("recording");

    let stream;
    let recorder;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      recorder = new MediaRecorder(stream);
    } catch {
      stream?.getTracks().forEach((track) => track.stop());
      fail("noMicrophone");
      return;
    }
    const chunks = [];
    const timer = setTimeout(() => job.stop(), MAX_RECORDING);
    job.release = () => {
      clearTimeout(timer);
      stream.getTracks().forEach((track) => track.stop());
    };
    job.stop = () => {
      if (recorder.state !== "inactive") recorder.stop();
    };
    if (!active()) {
      job.release();
      return;
    }
    recorder.ondataavailable = ({ data }) => chunks.push(data);
    recorder.onerror = () => fail("noMicrophone");
    recorder.onstop = async () => {
      job.release();
      if (!active()) return;
      setState("transcribing");
      const limit = setTimeout(() => job.controller.abort(), TIMEOUT);
      try {
        const response = await api(`/api/transcribe?language=${language}`, {
          method: "POST",
          headers: { "Content-Type": "application/octet-stream" },
          body: new Blob(chunks),
          signal: job.controller.signal,
        });
        if (!response.ok && response.status !== 422) throw new Error();
        // 422 : enregistrement vide ou illisible.
        const text = response.ok && (await response.json()).text;
        if (!active()) return;
        if (!text) {
          fail("nothingHeard");
          return;
        }
        current.current = null;
        setState("idle");
        callbacks.current.onText(text);
      } catch {
        fail("noVoice");
      } finally {
        clearTimeout(limit);
      }
    };
    recorder.start();
  }

  return {
    state,
    start,
    cancel,
    stop: () => current.current?.stop?.(),
    supported: Boolean(navigator.mediaDevices?.getUserMedia && window.MediaRecorder),
  };
}

// Lecture de la dernière réponse. Un seul élément audio : certains téléphones l'exigent.
export function useSpeaker(onProblem) {
  const audio = useRef(null);
  const request = useRef(null);

  function stop() {
    request.current?.abort();
    request.current = null;
    if (!audio.current) return;
    audio.current.pause();
    if (audio.current.src) URL.revokeObjectURL(audio.current.src);
    audio.current.removeAttribute("src");
  }
  useEffect(() => stop, []);

  async function play(sessionId) {
    stop();
    const controller = new AbortController();
    request.current = controller;
    const timer = setTimeout(() => controller.abort("timeout"), TIMEOUT);
    try {
      const response = await api("/api/speak", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: sessionId }),
        signal: controller.signal,
      });
      if (!response.ok) throw new Error();
      const sound = await response.blob();
      if (request.current !== controller) return;
      audio.current ??= new Audio();
      audio.current.src = URL.createObjectURL(sound);
      await audio.current.play();
    } catch (error) {
      // Lecture remplacée, ou bloquée par le navigateur : « Réécouter » reste disponible.
      if (request.current === controller && error?.name !== "NotAllowedError") onProblem("noVoice");
    } finally {
      clearTimeout(timer);
    }
  }

  return { play, stop };
}
