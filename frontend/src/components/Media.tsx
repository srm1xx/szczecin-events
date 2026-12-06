import { useState } from "react";

import type { EventSummary } from "../api/client";
import { monogram } from "../lib/format";

/** The source's own picture, or a short venue monogram when there is none. */
export function Media({ event, small = false, eager = false }: { event: EventSummary; small?: boolean; eager?: boolean }) {
  const [failed, setFailed] = useState(false);
  if (event.image_url && !failed) {
    return (
      <img
        src={event.image_url}
        alt=""
        loading={eager ? "eager" : "lazy"}
        referrerPolicy="no-referrer"
        onError={() => setFailed(true)}
      />
    );
  }
  const label = event.venue?.name ?? event.location_raw ?? "Szczecin Events";
  return (
    <span className={small ? "poster small" : "poster"} aria-hidden="true">
      <span className="poster-mark">{monogram(label)}</span>
      <span className="poster-name">{label}</span>
    </span>
  );
}
