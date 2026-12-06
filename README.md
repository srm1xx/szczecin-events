# Szczecin Events

Agregator wydarzeń lokalnych w Szczecinie. To praca inżynierska na ZUT: zbiera repertuary ze stron organizatorów, składa je w jedną bazę i pokazuje w katalogu z mapą, kontem użytkownika i rekomendacjami.

## Stack

- Backend: FastAPI, SQLAlchemy, PostgreSQL 17 + pgvector, APScheduler
- Frontend: React 19, Vite, TypeScript, i18next (PL/EN)
- Przepływ: worker co 6 h czyta aktywne źródła, zapisuje `raw_documents`, robi upsert wydarzeń, geokoduje miejsca i dokłada embeddingi

Źródła (14): 13 Muz, Filharmonia, Teatr Kana, Opera, Teatr Współczesny, Pleciuga, Teatr Polski, TRAFO, Zamek, Kino Pionier, Enea Arena, Muzeum Narodowe, MOK oraz miejski kalendarz [Wydarzenia Szczecin](https://wydarzenia.szczecin.eu) (sport, plener, spotkania, imprezy).

## Uruchomienie

Potrzebny jest Docker Desktop.

```bash
docker compose up -d --build
```

| Serwis   | Adres                            |
|----------|----------------------------------|
| Frontend | http://localhost:5173            |
| API      | http://localhost:8000/api/health |
| Postgres | localhost:5432                   |

Na starcie lecą migracje Alembic i seed kategorii, miejsc, źródeł oraz dwóch kont:

| Konto | Hasło | Rola |
|-------|-------|------|
| `admin@szczecin.events` | `admin1234` | admin (może odpalać scrape) |
| `demo@szczecin.events` | `demo1234` | zwykły użytkownik |

Worker odpala scrape przy starcie, potem co `SCRAPE_INTERVAL_HOURS` (domyślnie 6). Żeby odpalić jedno źródło ręcznie: zaloguj się jako admin → Źródła → Uruchom.

Wersja z zbudowanym frontendem (nginx na porcie 8080):

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
```

## Konfiguracja

Skopiuj `.env.example` do `.env`. Przydatne zmienne:

- `JWT_SECRET` – podpis tokenów
- `CONTACT_EMAIL` – kontakt przy geokodowaniu Nominatim
- `LLM_API_KEY` / `LLM_BASE_URL` / `LLM_MODEL` – asystent na `/assistant`. Bez klucza strona mówi, że asystent jest wyłączony. Pasuje OpenAI, Gemini (tryb OpenAI) albo lokalne Ollama.

## Funkcje

- Katalog z filtrami: kategoria, darmowe, wyszukiwanie, mapa
- Wyszukiwanie hybrydowe: pełny tekst + podobieństwo wektorowe
- Konta: rejestracja, profil z zainteresowaniami, zapisane wydarzenia, feed „Dla Ciebie”
- Podobne wydarzenia na karcie szczegółów (pgvector + MiniLM 384-d)
- Opisy rozbijane na nagłówki i listy, długie teksty zwijane
- Metryki jakości danych na stronie Źródeł (`/api/stats`)
- Asystent LLM (RAG): pytanie → kandydaci z embedingów → krótka odpowiedź

## Testy

```bash
cd backend
python -m pytest -q

cd frontend
npx tsc --noEmit
npm run build
```

CI: `.github/workflows/ci.yml` (pytest + tsc + build).

## Struktura

```
backend/app/
  api/           # events, auth, me, sources, stats, assistant
  scraping/      # adapters, pipeline, enrich
  embeddings/    # MiniLM, taste, recommend
  text/          # structure_description
  llm/           # opcjonalny klient chat
frontend/src/
  pages/         # Events, Event, Sources, Account, Assistant, …
```

## Scraping

Klient HTTP czyta `robots.txt` i trzyma odstęp między requestami do jednego hosta. Miejski kalendarz idzie z publicznych stron HTML (`wiadomosci.szczecin.eu/wydarzenia/…`), bo JSON API tego serwisu ma w robots `Disallow: /`. Enea Arena już daje mecze (King Szczecin, Chemik). Sport i imprezy są też rozpoznawane po tytułach.

## Dane

Treści wydarzeń należą do organizatorów. Aplikacja linkuje do źródeł; bilety i pełne szczegóły są u organizatora. Mapa: © OpenStreetMap.
