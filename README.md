# UpWatch – documentație proiect PPAW

UpWatch este un SaaS de monitorizare uptime. Clientul își adaugă **monitoare** (URL-uri de site-uri sau API-uri),
iar un motor de verificări le apelează periodic. Când un site pică se deschide un **incident**, iar când revine
incidentul se închide.

Ce poate face un client depinde de **planul** lui (Free / Pro / Business). Fiecare plan aduce:

- **funcționalități** (Features), de exemplu monitorizarea keyword sau SSL;
- **limite**: numărul de monitoare și intervalul minim de verificare;
- **credite** lunare, o monedă internă (asemănătoare tokenilor): fiecare verificare consumă credite.

Când creditele se termină, verificările se opresc până la luna următoare sau până la cumpărarea unui pachet de credite.
Plata este simulată.

- [Ghid de evaluare (grila PPAW)](#ghid-de-evaluare-grila-ppaw)
- [Proiectare](#proiectare)
- [Implementare](#implementare)
- [Utilizare](#utilizare)

---

## Ghid de evaluare (grila PPAW)

Fiecare criteriu din *Grila de evaluare a aplicației practice 2026–2027* și unde se găsește în proiect.
Linkurile duc direct la fișierul și linia din cod. Detaliile sunt în secțiunile de mai jos.

| # | Criteriu din grilă | Punctaj | Ce am implementat | Unde în cod |
|:-:|---|:-:|---|---|
| – | Oficiu | 1.0 p | – | – |
| 1 | Secțiune de admin (MVC sau API) cu CRUD pe 2 entități, D logic sau fizic, cel puțin o entitate cu cheie străină | 2.0 p | Back office **MVC** pentru staff. **Plan**: listă, detalii, adăugare, editare, dezactivare (ștergere logică). **Monitor**: listă, detalii, adăugare, editare, ștergere logică. Monitorul are cheie străină către client (`user`). În plus: Feature-uri, Pachete de credite, Abonamente, Facturi | [backoffice/views.py](backoffice/views.py#L81), [backoffice/urls.py](backoffice/urls.py), [monitoring/models.py](monitoring/models.py#L26) |
| 2 | Secțiune utilizator care afișează planurile și controalele funcționalității principale (cu API) | 1.0 p | Panou client **React**, care folosește doar API-ul REST: Planuri (alegere plan), Monitoare (funcționalitatea principală), Credite, Alerte | [frontend/src/features/](frontend/src/features), [api/plans/views.py](api/plans/views.py#L23), [api/monitors/views.py](api/monitors/views.py#L44) |
| 3 | Utilizare ORM | 1.0 p | Django ORM, **Code First**: 17 modele, migrări, constrângeri în baza de date (CHECK, UNIQUE, FK) | [monitoring/models.py](monitoring/models.py), [billing/models.py](billing/models.py), `*/migrations/` |
| 4 | Utilizarea nivelului Services | 1.0 p | Controller → **Service** → Repository. Controllerele (API și MVC) nu accesează direct ORM-ul | `*/services.py`, `*/repository.py`, [config/container.py](config/container.py#L31) |
| 5 | Logică de business în Services, folosită de pagina principală | 2.0 p | Planuri cu limite și funcționalități, **credite** consumate la fiecare verificare, reguli de **downgrade**, motorul de verificări cu incidente și alerte. Pagina principală (Monitoare) arată soldul, costul estimat și limitele planului | [billing/services.py](billing/services.py#L145), [credits/services.py](credits/services.py#L44), [monitoring/services.py](monitoring/services.py#L226) |
| 6 | Complexitate: cache, loguri, dependency injection, ștergere logică | 1.0 p | `CacheService` (cache pe disc), `LOGGING` cu fișier rotit zilnic și alerte pe Slack, containerul `dependency-injector`, `Monitor.is_deleted` | [config/cache.py](config/cache.py#L18), [config/settings.py](config/settings.py#L234), [config/container.py](config/container.py#L31), [monitoring/repository.py](monitoring/repository.py#L79) |
| 7 | Documentație | 1.0 p | Acest README, cu structura cerută: Proiectare, Implementare, Utilizare | [Proiectare](#proiectare) · [Implementare](#implementare) · [Utilizare](#utilizare) |
| ★ | **Bonus:** o operație din Services publică un eveniment preluat de minim 2 consumatori independenți | 1.0 p | `BillingService.subscription_create` / `subscription_cancel` publică `subscription_changed`. **Consumatorul 1** golește cache-ul, **consumatorul 2** trimite email clientului | [billing/events.py](billing/events.py#L23), [config/receivers.py](config/receivers.py), [alerts/receivers.py](alerts/receivers.py), [billing/tests.py](billing/tests.py) |
| | | **10.0 p** | | |

### Verificare rapidă (aproximativ 5 minute)

1. Rulați `start.bat` (PostgreSQL trebuie să fie pornit; instalarea completă e la [Instalare pentru programator](#instalare-pentru-programator)).
2. **Admin (criteriul 1):** deschideți `http://localhost:8000/backoffice/` cu contul de staff creat cu `createsuperuser`. Intrați la *Planuri* și *Monitoare*.
3. **Client (criteriile 2 și 5):** deschideți `http://localhost:5173` și intrați cu `ana@upwatch.test` / `UpWatch123!`, un cont de test din `seed` pe planul Pro.
4. **Bonus:** în panoul clientului, la *Planuri*, alegeți alt plan. În `logs/upwatch.log` apar abonamentul nou și emailul trimis de al doilea consumator.
5. **Teste:** `.venv\Scripts\python.exe manage.py test` (9 teste, printre care cele 4 pentru evenimente).

### 1. Secțiunea de admin: CRUD pe Plan și Monitor

| Planuri: listă, cu acțiunile Detalii / Editează | Monitoare: listă cu filtre, proprietarul este cheia străină |
|:-:|:-:|
| ![Back office – planuri](docs/screenshots/01-backoffice-plans.png) | ![Back office – monitoare](docs/screenshots/02-backoffice-monitors.png) |

| Operație | Plan | Monitor (FK `user` → `User`) |
|---|---|---|
| **C**reate | `/backoffice/plans/new/` | `/backoffice/monitors/new/` |
| **R**ead | `/backoffice/plans/`, `/backoffice/plans/<id>/` | `/backoffice/monitors/`, `/backoffice/monitors/<id>/` |
| **U**pdate | `/backoffice/plans/<id>/edit/` | `/backoffice/monitors/<id>/edit/` |
| **D**elete (logic) | câmpul *Activ (apare în ofertă)* debifat din editare. Regulă: nu se poate dezactiva un plan cu abonamente active | `/backoffice/monitors/<id>/delete/` setează `is_deleted` + `deleted_at` |

Ștergerea logică a monitorului păstrează istoricul (incidente, verificări), pentru că acestea fac referire la monitor ([monitoring/services.py](monitoring/services.py#L155)):

```python
def monitor_delete(self, monitor):
    if monitor.is_deleted:
        raise ValidationError(f"Monitorul „{monitor.name}” este deja șters.")
    monitor = self.repository.soft_delete(monitor)
```

### 2. Secțiunea utilizator (React + API)

| Planuri: `GET /api/v1/plans/`, `POST /api/v1/plans/<id>/subscribe/` | Monitoare, pagina principală: `GET /api/v1/monitors/` |
|:-:|:-:|
| ![Panou client – planuri](docs/screenshots/04-client-plans.png) | ![Panou client – monitoare](docs/screenshots/05-client-monitors.png) |

### 3–5. ORM, nivelul Services și logica de business

Fiecare cerere trece prin aceleași trei straturi, iar serviciile primesc dependențele prin containerul DI:

```
API (DRF) / Back office (MVC)  →  *Service (reguli de business)  →  *Repository (singurul acces la ORM)  →  PostgreSQL
```

Exemplu de regulă de business, la schimbarea planului ([billing/services.py](billing/services.py#L145)):

```python
monitor_count = self.monitor_repository.count_by_user(user)
if monitor_count > plan.max_monitors:
    raise ValidationError(
        f"Planul {plan.name} permite cel mult {plan.max_monitors} monitoare, iar clientul are {monitor_count}. ..."
    )
```

Pagina principală și formularul de monitor folosesc operațiile acestui nivel. Soldul de credite vine din
`CreditService.balance`, costul lunar estimat din `MonitorService.estimated_monthly_credits`, iar minimul de
interval din planul clientului:

| Formularul de monitor: minimul planului și costul estimat | Credite: sold, pachete, istoric |
|:-:|:-:|
| ![Monitor nou](docs/screenshots/06-client-new-monitor.png) | ![Credite](docs/screenshots/07-client-credits.png) |

### 6. Complexitate

| Cerință | Pe scurt | Detalii |
|---|---|---|
| Cache | Catalogul de planuri, abonamentul activ și soldul de credite, cu `get_or_set` | [Cerințe de complexitate](#cerințe-de-complexitate) |
| Loguri | Consolă + `logs/upwatch.log` (rotit zilnic, 14 zile), CRITICAL trimis pe Slack | [config/settings.py](config/settings.py#L234) |
| Dependency injection | `dependency-injector`: repository-uri Singleton, servicii Factory, `@inject` în controllere | [config/container.py](config/container.py#L31) |
| Ștergere logică | `Monitor.is_deleted` / `deleted_at`. Pentru comparație, `StatusPage` folosește ștergere fizică | [monitoring/repository.py](monitoring/repository.py#L79) |

### ★ Bonus: evenimente cu doi consumatori independenți

```mermaid
flowchart LR
    BS["BillingService<br/>subscription_create / cancel"] -- "publish() după commit" --> EV(("subscription_changed<br/>(Django signal)"))
    EV --> C1["Consumator 1: forwarder<br/>config/receivers.py"]
    C1 --> FX{{"RabbitMQ fanout<br/>upwatch.events"}}
    FX --> I1["fiecare instanță<br/>își golește cache-ul"]
    EV --> C2["Consumator 2: email<br/>alerts/receivers.py"]
    C2 -- "SendConfirmationEmail" --> Q[["RabbitMQ<br/>coada upwatch.email"]]
    Q --> W["email_worker<br/>(proces separat)"]
    Q -. "mesaj respins" .-> DLQ[["upwatch.email.dead"]]
```

Serviciul doar publică evenimentul ([billing/events.py](billing/events.py#L23)) și nu știe cine îl ascultă.
Evenimentul pleacă după commit, iar un consumator care cade nu îl oprește pe celălalt:

```python
def publish(signal, sender, **payload):
    def send():
        for receiver, result in signal.send_robust(sender=sender, **payload):
            if isinstance(result, Exception):
                logger.error("Listener %s failed", receiver.__qualname__, exc_info=result)
    transaction.on_commit(send)
```

Rezultatul în `logs/upwatch.log`, după schimbarea planului:

```
INFO billing.services: Subscription 6: ana@upwatch.test -> pro (monthly)
```

Iar în fereastra `email_worker`:

```
Procesez 3f6c…: ana@upwatch.test: [UpWatch] Planul tău este acum Pro
Trimis 3f6c…
```

---

## Proiectare

### Paradigme utilizate și de ce au fost alese

| Paradigmă | Unde | De ce |
|---|---|---|
| **ORM Code First** (Django ORM + migrări) | toate modelele din `accounts`, `billing`, `credits`, `monitoring`, `alerts`, `statuspages`, `audit` | Schema e scrisă o singură dată, în Python. Migrările țin baza PostgreSQL sincronizată cu codul, iar constrângerile (CHECK, UNIQUE, FK cu PROTECT) stau lângă model. |
| **MVC** (Django views + templates, Bootstrap) | back office-ul de administrare, `/backoffice/` | Pentru staff ajung pagini randate pe server: formularele Django validează și afișează erorile fără cod JavaScript. |
| **API REST** (Django REST Framework + JWT) | `/api/v1/`, consumat de panoul clientului | Panoul clientului e un SPA separat. API-ul e contractul dintre ele și poate fi testat independent (colecția Postman din `postman/`). |
| **SPA** (React + TypeScript) | `frontend/`, panoul clientului | Interfață rapidă, cu filtre și paginare în URL și cache de date (React Query). |
| **Arhitectură pe straturi + Dependency Injection** | `config/container.py` | Controller → Service → Repository. Regulile de business stau într-un singur loc și sunt folosite atât de back office, cât și de API. |

### Arhitectura aplicației

```mermaid
flowchart LR
    subgraph Client
        SPA["Panou client<br/>React SPA (frontend/)"]
    end
    subgraph Staff
        BO["Back office<br/>Django MVC (backoffice/)"]
    end
    SPA -- "JSON + JWT" --> API["API REST<br/>DRF (api/)"]
    API --> S
    BO --> S
    CMD["run_checks<br/>(comandă periodică)"] --> S
    subgraph S["Business layer – services"]
        AS[AccountService]
        BS[BillingService]
        CS[CreditService]
        MS[MonitorService]
        KS[CheckService]
        SS[StatusPageService]
        US[AuditService]
    end
    S --> R["Data access – repositories<br/>(singurul acces la ORM)"]
    R --> DB[(PostgreSQL)]
    KS --> HC["HttpChecker<br/>(apelează site-urile)"]
    C["DI container<br/>config/container.py"] -. "injectează" .-> API
    C -. "injectează" .-> BO
    C -. "injectează" .-> CMD
    BS -. "publică evenimente" .-> EV["Evenimente billing<br/>billing/events.py (Django signals)"]
    EV --> CL["Forwarder RabbitMQ (cache)<br/>config/receivers.py"]
    EV --> EL["Listener email<br/>alerts/receivers.py"]
```

**Modulele (aplicații Django):**

| Modul | Rol | Modele |
|---|---|---|
| `accounts` | utilizatori (clienți și staff), autentificare cu email | `User` |
| `billing` | planuri, funcționalități, abonamente, facturi | `Plan`, `Feature`, `PlanFeature`, `Subscription`, `Invoice` |
| `credits` | registrul de credite și pachetele de credite | `CreditTransaction`, `CreditPack` |
| `monitoring` | monitoare, rezultate ale verificărilor, incidente, motorul de verificări | `Monitor`, `CheckResult`, `Incident` |
| `alerts` | canale de alertă și alertele trimise | `AlertChannel`, `MonitorAlertChannel`, `AlertEvent` |
| `statuspages` | pagini de status publice | `StatusPage`, `StatusPageMonitor` |
| `audit` | jurnalul de acțiuni | `AuditLog` |
| `backoffice` | interfața MVC pentru staff | – |
| `api` | controllerele REST pentru clienți | – |
| `config` | setări, URL-uri, containerul DI | – |

Fiecare modul de domeniu are aceeași structură: `models.py` (entitățile), `repository.py` (accesul la date) și
`services.py` (regulile de business).

---

## Implementare

### Business layer

Toată logica stă în clasele din `*/services.py`. Controllerele (API și back office) doar citesc cererea, apelează
un serviciu și întorc răspunsul. Când o regulă e încălcată, serviciul ridică `ValidationError`, pe care API-ul îl
transformă în 400, iar back office-ul îl afișează în formular.

| Serviciu | Reguli principale |
|---|---|
| `BillingService` | Un client are un singur abonament activ (la schimbare, cel vechi se anulează). Un plan plătit emite o factură (plată simulată) și adaugă creditele planului. **Downgrade:** nu se poate trece pe un plan care permite mai puține monitoare decât are clientul; monitoarele de un tip pe care noul plan nu îl include (Keyword, SSL) sunt puse pe pauză, iar intervalele sub minimul planului sunt mărite la acel minim. Cumpărarea unui pachet de credite creează factură și credite într-o singură tranzacție. Catalogul de planuri e ținut în cache. |
| `CreditService` | Soldul este suma tranzacțiilor din registru (`CreditTransaction`), deci nu există un câmp de sold care să se desincronizeze. Creditele planului se acordă o dată pe lună calendaristică; cele nefolosite se reportează. Costul unei verificări: HTTP 1 credit, Keyword 2, SSL 1. |
| `MonitorService` | Clientul are nevoie de un abonament activ și poate avea cel mult `max_monitors` monitoare. Intervalul trebuie să fie ≥ `min_check_interval_sec` din plan. Tipul de monitor trebuie inclus în plan (Keyword și SSL cer funcționalitățile `keyword_monitoring` / `ssl_monitoring`). Ștergerea este logică. |
| `CheckService` | `run_due_checks()` ia monitoarele scadente, grupate pe client. Acordă creditele lunii, rulează doar câte verificări permite soldul, deschide sau închide incidente și scade creditele consumate. Fiecare client e procesat atomic. |
| `AlertService` | Când un monitor cade sau își revine, trimite câte un mesaj pe fiecare canal activ al monitorului (email, Discord, Slack sau webhook), după commit și pe un fir separat, ca verificările să nu aștepte. Fiecare încercare se salvează ca `AlertEvent` (trimisă / eșuată, cu eroarea). Un plan permite cel mult `max_alert_channels` canale; Discord, Slack și webhook cer funcționalitatea `webhook_alerts` (planul Free trimite doar pe email). URL-ul se verifică după tip, iar un canal nou primește alertele tuturor monitoarelor clientului. Emailurile se afișează în consolă până se setează `EMAIL_URL` (SMTP) în `.env`. |
| `AccountService` | Activare / dezactivare cont client (staff-ul nu poate fi gestionat din back office), înregistrare cu planul Free. |
| `StatusPageService` | Pagini de status: publicare / ascundere, ștergere fizică. |

**Pagina principală a clientului** (`/monitors` în SPA) folosește operațiile acestui nivel:

- lista paginată de monitoare;
- soldul de credite și costul lunar estimat (`CreditService`, `MonitorService.estimated_monthly_credits`);
- avertismentul când creditele nu ajung până la sfârșitul lunii.

În formularul de monitor, tipurile neincluse în plan apar blocate („plan superior”), iar sub interval se afișează
costul estimat în credite.

### Cerințe de complexitate

| Cerință | Implementare |
|---|---|
| **Cache** | `CacheService` (`config/cache.py`), înregistrat ca Singleton în containerul DI și injectat prin constructor în `BillingService` și `CreditService`. Metode: `get`, `set`, `is_set`, `get_or_set`, `remove`, `remove_by_prefix`, `clear`. În cache stau: catalogul de planuri, pachetele de credite active, soldul de credite al fiecărui client și abonamentul activ al fiecărui client (10 minute). Orice modificare golește intrarea afectată: abonamentul și catalogul de planuri sunt golite pe fiecare instanță, prin evenimentele de billing trimise pe RabbitMQ (vezi rândul **Evenimente**); editarea unui plan golește toate abonamentele din cache (`remove_by_prefix`). Cache-ul este pe disc (`.cache/`), nu în memorie, pentru că serverul web și motorul de verificări (`run_checks`) sunt procese separate. O a doua instanță a serverului primește alt folder (`CACHE_DIR=.cache-8001`), ca o mașină separată. |
| **Loguri** | `LOGGING` din `config/settings.py`: consolă + fișierul `logs/upwatch.log`, cu un fișier nou în fiecare noapte și ultimele 14 zile păstrate. Se scriu: cont nou, login reușit și **eșuat** (fără parolă), activare/dezactivare client, abonamente create/anulate, **downgrade blocat**, facturi plătite/eșuate, pachete cumpărate, credite adăugate/consumate, monitoare create/modificate/șterse, monitoare căzute/revenite, modificări de plan/pachet din back office și erorile 500 (`django.request`, cu traceback). Nivelul se schimbă cu `LOG_LEVEL` din `.env` (`DEBUG` arată și hit/miss pentru cache). Mesajele **CRITICAL** (planul implicit lipsește, deci nu se mai pot crea conturi; o rulare a verificărilor a căzut) se trimit și pe **Slack** prin `SlackHandler` (`config/slack.py`), dacă `SLACK_WEBHOOK_URL` e setat în `.env`. |
| **Dependency injection** | Biblioteca `dependency-injector`. Containerul din `config/container.py` are repository-urile ca Singleton și serviciile ca Factory (instanță nouă la fiecare injectare). Containerul e creat la pornire în `config/apps.py`. Controllerele API primesc serviciile în constructor, iar view-urile, formularele și comanda `run_checks` primesc serviciile ca parametri, cu `@inject` + `Provide[Container.x]`. |
| **Evenimente** (bonus) | `BillingService` nu mai golește singur cache-ul: anunță ce s-a întâmplat prin trei evenimente (Django signals, `billing/events.py`) și nu știe cine le ascultă. `subscription_changed` (abonament creat sau anulat), `credit_pack_bought` (pachet cumpărat) și `plan_updated` (plan sau funcționalitate modificată de staff). Evenimentul pleacă abia după commit (`transaction.on_commit`), deci un listener nu vede niciodată o modificare anulată, iar `send_robust` face ca un listener care cade să nu-i oprească pe ceilalți (eroarea se scrie în log). Doi consumatori independenți: **forwarderul** (`config/receivers.py`) trimite `subscription_changed` și `plan_updated` pe exchange-ul fanout RabbitMQ `upwatch.events`, iar fiecare instanță a serverului (abonată la pornire, cu o coadă proprie) își golește din cache abonamentul clientului sau catalogul de planuri; fără broker se golește măcar cache-ul instanței curente; **listenerul de email** (`alerts/receivers.py`) pune în coada RabbitMQ `upwatch.email` comanda `SendConfirmationEmail` (confirmarea planului, anularea sau chitanța pachetului), iar procesul separat `email_worker` trimite emailul, ca cererea să nu aștepte serverul de mail; un mesaj care eșuează ajunge în coada `upwatch.email.dead`. Ordinea consumatorilor e dată de prioritate (`events.connect`, forwarder 0, email 2). Detalii și observații: [docs/lab13.md](docs/lab13.md). `subscription_changed` are ambii consumatori. Fiecare listener se conectează în `ready()` al aplicației lui. Testele din `billing/tests.py` verifică fiecare eveniment. |
| **Ștergere logică** | `Monitor` are `is_deleted` / `deleted_at`. Monitorul șters dispare din liste, dar incidentele și istoricul rămân. Pentru comparație, `StatusPage` folosește ștergere fizică. |

### Biblioteci suplimentare

**Backend** (`requirements.txt`):

| Bibliotecă | Pentru ce |
|---|---|
| `djangorestframework` | API REST: APIView, serializere, throttling |
| `djangorestframework_simplejwt` | autentificare JWT (access 15 min, refresh 1 zi) |
| `django-cors-headers` | permite SPA-ului de pe alt port să apeleze API-ul |
| `django-environ` | citirea setărilor din `.env` |
| `dependency-injector` | containerul DI |
| `psycopg` | driver PostgreSQL |

**Frontend** (`frontend/package.json`): React 19, TypeScript, Vite, `react-router` și `@tanstack/react-query`
(cache și reîncărcarea datelor de la server).

### Secțiuni de cod și abordări deosebite

- **Registrul de credite** (`credits/`): fiecare mișcare de credite e o linie cu semn (+ acordare / cumpărare,
  − verificări), iar soldul e `SUM(amount)`. Istoricul e complet și auditabil.
- **Motorul de verificări** (`monitoring/checker.py`, `CheckService`): folosește doar biblioteca standard
  (`urllib`), fără dependențe noi. Un monitor e „up” doar dacă primește codul HTTP așteptat; pentru tipul
  Keyword, textul căutat trebuie să apară și în răspuns.
- **Monitoarele scadente** se aleg direct în SQL: `last_checked_at + interval_sec <= acum`, calculat cu
  `ExpressionWrapper`.
- **Numerotarea facturilor**: `INV-<an>-<număr>`, continuă de la ultima factură din anul respectiv.
- **Constrângeri în baza de date**: de exemplu, o factură are exact unul dintre abonament și pachet de credite,
  iar timeout-ul unui monitor e mai mic decât intervalul (API-ul acceptă 1–30 s, ca un site lent să nu
  întârzie verificările celorlalți clienți).
- **Motor de verificări rezistent la erori**: orice eroare a unui monitor (rețea, header invalid, răspuns
  stricat) îl marchează „down”; dacă verificările unui client cad, se face rollback doar pentru el, iar
  ceilalți sunt verificați în continuare.
- **Protecții**: login limitat la 10 încercări pe minut per IP și cont nou la 10 pe oră (throttling DRF);
  pagina de test `/test-db/` e vizibilă doar pentru staff.
- **Căutarea clienților** în formularele back office-ului (`/backoffice/clients/search/`): sugestii pe măsură
  ce scrii, cel mult 10 rezultate, în loc de o listă cu toți clienții.
- **Paginare** în toate listele back office-ului (25 pe pagină) și în API-ul de monitoare (12 pe pagină).

---

## Utilizare

### Instalare pentru programator

Cerințe: Python 3.12+ (testat cu 3.14), PostgreSQL 17, Node.js 22+ (testat cu 24).

1. Creează baza de date `upwatch` în PostgreSQL.
2. Instalează backend-ul:
   ```bash
   python -m venv .venv
   .venv\Scripts\activate          # Linux / macOS: source .venv/bin/activate
   pip install -r requirements.txt
   copy .env.example .env          # apoi completează SECRET_KEY și datele PostgreSQL
   python manage.py migrate
   python manage.py createsuperuser   # contul de staff pentru back office
   python manage.py seed              # date de test: planuri, 84 de clienți, monitoare, facturi, credite
   python manage.py runserver 8000
   ```
   Emailurile către clienți trec prin RabbitMQ (Docker), trimise de un worker separat (în alt terminal):
   ```bash
   docker run -d --name rabbitmq -p 5672:5672 -p 15672:15672 rabbitmq:management   # prima dată; apoi: docker start rabbitmq
   python manage.py email_worker      # administrare: http://localhost:15672 (guest / guest)
   ```
3. Pornește frontend-ul (în alt terminal):
   ```bash
   cd frontend
   npm install
   npm run dev                     # http://localhost:5173, cererile /api merg către Django pe :8000
   ```
4. Motorul de verificări pornește singur odată cu `runserver`, pe un fir de execuție separat, și verifică
   monitoarele scadente la fiecare 30 de secunde (`CHECK_INTERVAL_SEC` în `.env`). Nu e nevoie de altă comandă.

**Pornire rapidă (Windows):** după instalare, dublu-click pe `start.bat` din rădăcina proiectului. Aplică migrările,
pornește RabbitMQ (`docker start rabbitmq`), API-ul (cu verificările), workerul de email, panoul clientului și site-ul demo (`demo/demo_site.py`, `http://127.0.0.1:8765/`),
deschide browserul și afișează datele monitorului demo. PostgreSQL trebuie să ruleze deja.

**Demo cădere:** adaugă în contul de prezentare monitorul `http://127.0.0.1:8765/` (HTTP, GET, cod 200), apoi rulează
`simulate_site_down.bat`. Site-ul demo răspunde HTTP 503 până apeși o tastă: în 30-60 de secunde monitorul devine
DOWN și pleacă alertele, iar după tastă revine UP și pleacă alerta de revenire.

**Demo log CRITICAL:** `simulate_critical_log.bat` scrie un log CRITICAL simulat; cu `SLACK_WEBHOOK_URL` setat în
`.env`, mesajul apare în canalul Slack în câteva secunde (și în `logs/upwatch.log`).

Comenzi utile:

| Comandă | Ce face |
|---|---|
| `python manage.py seed --reset` | șterge datele de test (`*@upwatch.test`) și le creează din nou |
| `python manage.py seed --reset --clients 200` | aceleași date de test, dar cu 200 de clienți generați |
| `python manage.py run_checks` | o singură rundă de verificări |
| `python manage.py test billing` | testele evenimentelor (creează o bază de test temporară) |
| `python manage.py email_worker` | trimite emailurile din coada RabbitMQ (se pot porni mai multe; `--delay 0` fără pauza simulată) |
| `python manage.py run_checks --loop` | verificările ca proces separat (cu `RUN_CHECKS_WITH_SERVER=False`, ca să nu ruleze de două ori) |
| `npm run typecheck`, `npm run lint` | verificări pentru frontend |

### Instalare la beneficiar

1. În `.env`: `DEBUG=False`, un `SECRET_KEY` nou și lung, `ALLOWED_HOSTS` cu domeniul real și datele PostgreSQL
   de producție.
2. `pip install -r requirements.txt`, apoi `python manage.py migrate` și `python manage.py createsuperuser`
   (fără `seed`).
3. `python manage.py collectstatic`, apoi Django rulat sub un server WSGI/ASGI în spatele unui reverse proxy (HTTPS).
4. `cd frontend && npm ci && npm run build`. Folderul `frontend/dist/` se servește ca site static, iar proxy-ul
   trimite `/api/` către Django.
5. `RUN_CHECKS_WITH_SERVER=False` în `.env` (serverul de producție are mai multe procese, iar fiecare ar porni
   verificările), apoi `python manage.py run_checks --loop` rulat ca serviciu permanent (systemd sau Windows Service), sau
   `run_checks` pornit periodic de un planificator (cron / Task Scheduler).

### Mod de utilizare

**Client** (panoul de la `http://localhost:5173`; conturile de test din `seed` au parola din
`accounts/management/commands/seed.py`, de exemplu `ana@upwatch.test` pe Pro sau `andrei@upwatch.test` pe Free):

1. **Monitoare**: lista cu căutare, filtru de status și paginare, plus soldul de credite. Din „Adaugă monitor”
   alegi URL-ul, tipul și intervalul; costul estimat apare sub formular.
2. **Planuri**: alegi Free / Pro / Business, lunar sau anual. Un plan plătit emite o factură și adaugă creditele.
3. **Credite**: soldul, istoricul tranzacțiilor și cumpărarea unui pachet (S / M / L).

**Staff** (back office-ul de la `http://localhost:8000/backoffice/`, cu contul creat prin `createsuperuser`):

- **Planuri, Funcționalități, Pachete de credite**: CRUD pe oferta comercială.
- **Clienți**: căutare, activare / dezactivare, detalii cu abonamente, facturi și sold de credite.
- **Abonamente**: atribuirea unui plan unui client (cu toate regulile de business) și anulare.
- **Facturi**: marcare ca plătită sau eșuată.
- **Monitoare**: CRUD complet, inclusiv ștergere logică. **Incidente**: doar vizualizare.
- **Test bază de date** (`http://localhost:8000/test-db/`, tot cu cont staff): conexiunea la PostgreSQL,
  planurile și monitoarele.
- **Pagini de status**: publicare și ștergere fizică. **Audit**: jurnalul de acțiuni.

**API** (`/api/v1/`, autentificare `Authorization: Bearer <access>`):

| Metodă | Endpoint | Descriere |
|---|---|---|
| POST | `/auth/register/`, `/auth/token/`, `/auth/token/refresh/` | cont nou, login, reîmprospătarea tokenului |
| GET | `/auth/me/` | clientul curent, cu planul și funcționalitățile |
| GET, POST | `/monitors/` | lista paginată, 12 pe pagină (`?status=`, `?search=`, `?sort=name\|status\|last_checked`, `?page=`), cu ultimele 40 de verificări și timpul mediu de răspuns ale fiecărui monitor; adăugare |
| GET, PUT, DELETE | `/monitors/<id>/` | detalii, modificare (inclusiv `request_headers`, trimise la fiecare verificare, și `alert_channel_ids`, canalele care primesc alertele), ștergere logică |
| GET | `/monitors/<id>/history/` | uptime și timp mediu de răspuns pe 24 h, ultimele 20 de verificări, ultimele 10 incidente |
| GET | `/plans/` | catalogul de planuri (public, din cache) |
| POST | `/plans/<id>/subscribe/` | schimbarea planului (`{"billing_cycle": "monthly" \| "yearly"}`) |
| GET | `/credits/`, `/credits/transactions/`, `/credits/packs/` | sold, istoric, pachete |
| POST | `/credits/packs/<id>/buy/` | cumpărarea unui pachet |
| GET, POST | `/alerts/channels/` | canalele de alertă ale clientului (URL-ul webhook-ului se vede doar trunchiat), adăugare |
| DELETE | `/alerts/channels/<id>/` | ștergerea unui canal |
| POST | `/alerts/channels/<id>/test/` | trimite un mesaj de test pe canal (400 cu eroarea dacă nu ajunge) |
