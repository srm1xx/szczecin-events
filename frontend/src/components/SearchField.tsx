import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useLocation, useNavigate, useSearchParams } from "react-router-dom";

import { SearchIcon } from "./icons";

/** Search that lives in the address: typing on the listing filters it; typing elsewhere goes to the listing. */
export function SearchField({ className }: { className: string }) {
  const { t } = useTranslation();
  const [params] = useSearchParams();
  const location = useLocation();
  const navigate = useNavigate();
  const urlValue = location.pathname === "/" ? (params.get("q") ?? "") : "";
  const [value, setValue] = useState(urlValue);
  const typed = useRef(false);

  useEffect(() => {
    if (!typed.current) setValue(urlValue);
  }, [urlValue]);

  useEffect(() => {
    if (!typed.current) return;
    const timer = setTimeout(() => {
      typed.current = false;
      const next = new URLSearchParams(location.pathname === "/" ? params : undefined);
      if (value.trim()) next.set("q", value.trim());
      else next.delete("q");
      if (next.toString() === new URLSearchParams(location.search).toString() && location.pathname === "/") return;
      navigate({ pathname: "/", search: next.toString() }, { replace: location.pathname === "/" });
    }, 300);
    return () => clearTimeout(timer);
  }, [value, location.pathname, location.search, navigate, params]);

  return (
    <form
      className={className}
      role="search"
      onSubmit={(e) => {
        e.preventDefault();
        typed.current = true;
        setValue((v) => v + "");
      }}
    >
      <SearchIcon />
      <input
        type="search"
        value={value}
        placeholder={t("search.placeholder")}
        aria-label={t("search.label")}
        onChange={(e) => {
          typed.current = true;
          setValue(e.target.value);
        }}
      />
    </form>
  );
}
