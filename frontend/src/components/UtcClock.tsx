import { useEffect, useState } from "react";
import { utcLabel } from "../utc";

/** Horloge UTC du poste (les heures de réception font foi côté serveur). */
export function UtcClock() {
  const [now, setNow] = useState(new Date());
  useEffect(() => { const t = setInterval(() => setNow(new Date()), 1000); return () => clearInterval(t); }, []);
  return <span className="clock" title="Heure UTC">{utcLabel(now)}:{String(now.getUTCSeconds()).padStart(2, "0")}</span>;
}
