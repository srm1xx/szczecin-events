import { useMutation, useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";

import { askAssistant, getAssistantStatus } from "../api/client";
import { EventCard } from "../components/EventRow";

export default function AssistantPage() {
  const { t } = useTranslation();
  const [question, setQuestion] = useState("");
  const status = useQuery({ queryKey: ["assistant-status"], queryFn: getAssistantStatus });
  const ask = useMutation({ mutationFn: askAssistant });

  const onSubmit = (event: FormEvent) => {
    event.preventDefault();
    const text = question.trim();
    if (text.length < 3 || ask.isPending) return;
    ask.mutate(text);
  };

  return (
    <div className="wrap narrow">
      <div className="page-head">
        <h1>{t("assistant.title")}</h1>
        <p>{t("assistant.lead")}</p>
      </div>

      {status.data && !status.data.enabled ? (
        <div className="state">{t("assistant.disabled")}</div>
      ) : (
        <form className="auth-form" onSubmit={onSubmit}>
          <label>
            <span>{t("assistant.question")}</span>
            <textarea
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              rows={3}
              maxLength={400}
              placeholder={t("assistant.placeholder")}
              required
            />
          </label>
          <button type="submit" className="btn primary" disabled={ask.isPending || question.trim().length < 3}>
            {ask.isPending ? t("assistant.thinking") : t("assistant.ask")}
          </button>
        </form>
      )}

      {ask.isError && <div className="state" role="alert">{t("assistant.error")}</div>}

      {ask.data?.answer && (
        <section className="assistant-answer">
          <h2>{t("assistant.answer")}</h2>
          <p>{ask.data.answer}</p>
        </section>
      )}

      {(ask.data?.events.length ?? 0) > 0 && (
        <section className="more">
          <div className="more-head">
            <h2>{t("assistant.events")}</h2>
          </div>
          <div className="cards">
            {ask.data!.events.map((event, index) => (
              <EventCard key={event.id} event={event} index={index} onGround />
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
