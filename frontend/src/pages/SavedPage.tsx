import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { Link, Navigate } from "react-router-dom";

import { getSaved } from "../api/client";
import { EventCard } from "../components/EventRow";
import { useAuth } from "../lib/auth";

export default function SavedPage() {
  const { t } = useTranslation();
  const { user, loading } = useAuth();
  const saved = useQuery({
    queryKey: ["saved", "page"],
    queryFn: () => getSaved(1, 48),
    enabled: Boolean(user),
  });

  if (loading) return <div className="wrap state">{t("auth.loading")}</div>;
  if (!user) return <Navigate to="/login?next=/saved" replace />;

  return (
    <div className="wrap">
      <div className="page-head">
        <h1>{t("account.savedEvents")}</h1>
        <p>
          <Link to="/account">{t("account.backProfile")}</Link>
        </p>
      </div>
      {saved.isPending ? (
        <div className="state">{t("auth.loading")}</div>
      ) : (saved.data?.items.length ?? 0) === 0 ? (
        <div className="state">{t("account.noSaved")}</div>
      ) : (
        <div className="cards">
          {saved.data!.items.map((event, index) => (
            <EventCard key={event.id} event={event} index={index} onGround />
          ))}
        </div>
      )}
    </div>
  );
}
