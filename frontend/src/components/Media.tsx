import { useState } from "react";

import type { EventSummary } from "../api/client";

/** The source's own picture, or the venue's name set in the accent field when there is none. */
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
  return (
    <span className={small ? "poster small" : "poster"} aria-hidden="true">
      {event.venue?.name ?? event.location_raw ?? "Szczecin"}
    </span>
  );
}
