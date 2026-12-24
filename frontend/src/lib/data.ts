import { useCallback, useEffect, useState } from "react";
import { api, type Photo, type Status, type Subject } from "./api";

export function useStatus() {
  const [status, setStatus] = useState<Status | null>(null);
  const [lost, setLost] = useState(false);
  useEffect(() => {
    const events = new EventSource("/api/index/events");
    events.onmessage = (event) => {
      setStatus(JSON.parse(event.data));
      setLost(false);
    };
    events.onerror = () => setLost(true); // the browser reconnects by itself
    return () => events.close();
  }, []);
  return { status, lost };
}

/** `refresh` changes when there may be something new to load. */
export function useLibrary(refresh: string) {
  const [photos, setPhotos] = useState<Photo[] | null>(null);
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [error, setError] = useState("");

  const reloadSubjects = useCallback(async () => setSubjects(await api.subjects()), []);

  useEffect(() => {
    let current = true;
    Promise.all([api.photos(), api.subjects()])
      .then(([p, s]) => {
        if (!current) return;
        setPhotos(p);
        setSubjects(s);
        setError("");
      })
      .catch((e: Error) => current && setError(e.message));
    return () => {
      current = false;
    };
  }, [refresh]);

  return { photos, subjects, reloadSubjects, error };
}
