# Laborator 13: evenimente, Message Queue și Publish/Subscribe

## 1. Publish/Subscribe in-process (Exercițiul 1)

**Evenimentele** (timpul trecut, descriu un fapt): `subscription_changed`, `credit_pack_bought`, `plan_updated`
([billing/events.py](../billing/events.py)). `BillingService` le publică după commit și nu știe cine le ascultă.

| Consumator | Prioritate | Responsabilitate |
|---|---|---|
| forwarder ([config/receivers.py](../config/receivers.py)) | 0 | trimite evenimentul pe exchange-ul RabbitMQ (Exercițiul 3), care golește cache-ul tuturor instanțelor |
| email ([alerts/receivers.py](../alerts/receivers.py)) | 2 | trimite comanda de email în coada RabbitMQ |

- Ordinea: `events.connect(signal, receiver, priority, uid)` rulează consumatorii crescător după prioritate
  (echivalentul `ExecutionPriority`); testul `test_listeners_run_in_priority_order_not_connect_order`.
- Eroarea unui consumator: `send_robust` o scrie în log și ceilalți rulează în continuare
  (testul `test_a_failing_listener_does_not_stop_the_others`).

## 2. Message Queue cu RabbitMQ (Exercițiul 2)

**Comanda aleasă:** `SendConfirmationEmail` ([alerts/commands.py](../alerts/commands.py)), numele la imperativ.
Este o **comandă**, nu un eveniment: cere un singur lucru (trimite acest email), are un singur destinatar (workerul de
email) și trebuie executată o singură dată. Trimiterea emailului nu trebuie să întârzie răspunsul către client
(un server SMTP lent poate dura secunde), deci se face într-un proces separat.

```
BillingService --(subscription_changed)--> listener email --SendConfirmationEmail--> [upwatch.email] --> email_worker
                                                                                          | nack
                                                                                          v
                                                               upwatch.dead-letter --> [upwatch.email.dead]
```

- Producător: `send_command` ([config/messaging.py](../config/messaging.py)), coadă durabilă, mesaj persistent, `message_id` unic.
- Worker: `python manage.py email_worker` ([email_worker.py](../alerts/management/commands/email_worker.py)),
  `prefetch_count=1`, `auto_ack=False`, ack doar după trimitere; la eroare `nack(requeue=False)`, iar mesajul ajunge
  în coada de mesaje moarte `upwatch.email.dead`.

### Observații (rulate pe 14.12.2026, workerul cu `--delay 2` simulează un server de mail lent)

**a) Două instanțe ale workerului, 6 comenzi.** Mesajele se împart pe rând (round-robin):

```
[A] exp1 1   [B] exp1 2
[A] exp1 3   [B] exp1 4
[A] exp1 5   [B] exp1 6
```

Fiecare mesaj ajunge la un singur worker (competing consumers). Cu `prefetch_count=1` un worker primește mesajul
următor abia după ack, deci un worker lent nu adună mesaje pe care celălalt le-ar putea procesa. Cele 6 emailuri
s-au trimis în ~6 s în loc de ~12 s cu un singur worker.

**b) Ambii workeri opriți, 3 comenzi trimise.** În interfața de administrare (Queues → `upwatch.email`):
`Ready = 5`, `Unacked = 0`, `Consumers = 0` (cele 3 noi plus 2 rămase de la punctul c, vezi mai jos).
Mesajele așteaptă în coadă: aplicația web nu a dat nicio eroare, clientul nu a observat nimic.
La repornirea unui worker, acesta a preluat imediat toate cele 5 mesaje, în ordinea în care au intrat în coadă.

**c) Worker oprit în timpul procesării (înainte de ack).** Worker pornit cu `--delay 15`, o comandă trimisă:

| Moment | Ready | Unacked | Consumers |
|---|---|---|---|
| workerul procesează mesajul | 0 | 1 | 1 |
| workerul este oprit forțat | 1 | 0 | 0 |
| un worker nou pornește | 0 | 0 | 1 |

Mesajul nu se pierde: fără ack, la închiderea conexiunii RabbitMQ îl pune înapoi în coadă și îl dă următorului worker,
cu marcajul `redelivered` (în log: `Procesez … exp3 1 (relivrat)`). Același lucru s-a întâmplat la a): workerii opriți
în timp ce procesau mesajele 5 și 6 le-au lăsat neconfirmate, iar acestea au fost relivrate.

Consecință: livrarea este **at-least-once**. Dacă workerul cade după ce emailul a plecat, dar înainte de ack, emailul
se trimite de două ori. Pentru o trimitere exact o dată, workerul ar trebui să rețină `message_id`-urile deja procesate
(consumator idempotent).

## 3. Publish/Subscribe printr-un broker (Exercițiul 3)

**Evenimentele mutate pe broker:** `subscription_changed` și `plan_updated`, adică exact cele care golesc cache-ul.
Când aplicația rulează pe mai multe instanțe, fiecare are cache-ul ei; o modificare făcută printr-o instanță trebuie
să golească cache-ul tuturor, altfel celelalte servesc 10 minute planul sau abonamentul vechi.

```
BillingService --(plan_updated)--> forwarder (prioritate 0) --> exchange fanout upwatch.events
                                                                   |-> amq.gen-… (instanța :8000) -> golește cache-ul :8000
                                                                   |-> amq.gen-… (instanța :8001) -> golește cache-ul :8001
```

- Forwarderul in-process ([config/receivers.py](../config/receivers.py)) reutilizează infrastructura de la Exercițiul 1:
  este doar încă un consumator, cu prioritatea 0. Consumatorul in-process de cache a fost scos.
- Fiecare instanță se abonează la pornire (`ProjectConfig.ready()`, pe un fir separat, [config/apps.py](../config/apps.py)):
  coadă exclusivă cu nume generat de broker, legată de exchange, `auto_ack=True` ([config/messaging.py](../config/messaging.py)).
- Dacă RabbitMQ nu răspunde, forwarderul golește măcar cache-ul instanței curente (testul
  `test_without_rabbitmq_the_local_cache_is_still_cleared`). Dacă brokerul cade, abonarea se reface singură la 5 s și
  golește cache-ul, pentru evenimentele pierdute între timp.
- Pentru a simula două mașini, a doua instanță primește alt folder de cache: `CACHE_DIR=.cache-8001`.

### Test (14.12.2026)

```powershell
$env:RUN_CHECKS_WITH_SERVER="False"; python manage.py runserver 8000 --noreload
$env:RUN_CHECKS_WITH_SERVER="False"; $env:CACHE_DIR=".cache-8001"; python manage.py runserver 8001 --noreload
```

| Pas | :8000 (`GET /api/v1/plans/`) | :8001 |
|---|---|---|
| ambele instanțe pun catalogul în cache | Free, Pro, Business | Free, Pro, Business |
| planul Pro redenumit (prin serviciu, din alt proces) | **Pro (test Lab 13)** | **Pro (test Lab 13)** |
| control: redenumit cu RabbitMQ inaccesibil | Pro (fara broker) | Pro (test Lab 13) ← cache vechi |
| redenumit înapoi, cu brokerul pornit | Pro | Pro |

În interfața de administrare, Exchanges → `upwatch.events` → Bindings arată două cozi `amq.gen-…`, câte una pentru fiecare
instanță. La oprirea instanțelor, cozile dispar (0 bindings). La un `docker restart rabbitmq`, instanțele au scris
`RabbitMQ unavailable, subscribing again in 5s` și s-au abonat din nou, cu cozi noi.

### Răspunsuri

**Ce se întâmplă dacă ambele instanțe folosesc aceeași coadă, cu nume fix?** Coada devine una de lucru partajată, ca la
Exercițiul 2: cele două instanțe sunt *competing consumers*, iar fiecare mesaj ajunge la **o singură** instanță (pe rând).
O singură instanță își golește cache-ul, cealaltă rămâne cu datele vechi, deci invalidarea nu mai funcționează.
Fanout copiază mesajul în fiecare coadă legată de exchange; o coadă proprie per instanță înseamnă o copie per instanță.

**De ce aici `autoAck: true`, iar la Exercițiul 2 `autoAck: false`?**
- Exercițiul 3, `auto_ack=True`: **at-most-once**. Mesajul e considerat livrat când pleacă din broker; dacă instanța
  cade înainte să-l aplice, se pierde. E acceptabil: pierderea costă doar o intrare veche în cache până expiră
  (10 minute), iar coada e oricum exclusivă și dispare odată cu instanța, deci nu are cine să-l reia. În plus, la
  reconectare instanța își golește cache-ul.
- Exercițiul 2, `auto_ack=False`: **at-least-once**. Ack-ul se trimite abia după ce emailul a plecat; dacă workerul cade
  înainte, mesajul revine în coadă și îl preia alt worker (observația c). Un email pierdut nu se mai recuperează, deci
  aici livrarea trebuie garantată, cu riscul unui duplicat.

## 4. Message Queue vs. Publish/Subscribe

| | Message Queue (Exercițiul 2) | Publish/Subscribe (Exercițiul 3) |
|---|---|---|
| Mesaj | comandă, la imperativ: `SendConfirmationEmail` | eveniment, la trecut: `plan_updated` |
| Cine primește | **un singur** worker (round-robin între cei 2) | **fiecare** abonat primește o copie (ambele instanțe) |
| Coadă | una, durabilă, cu nume fix `upwatch.email` | câte una per abonat, exclusivă, nume generat `amq.gen-…` |
| Exchange | cel implicit (direct, după numele cozii) | fanout `upwatch.events` |
| Fără consumatori | mesajele se adună în coadă și așteaptă (Ready = 5) | nu există cozi, mesajul se pierde (nimeni nu are nevoie de el) |
| Ack / garanție | manual, at-least-once | automat, at-most-once |
| Mai mulți consumatori | împart munca (scalare) | fiecare face aceeași acțiune la el (sincronizare) |
| Eroare la procesare | mesajul merge în coada de mesaje moarte `upwatch.email.dead` | se scrie în log, cache-ul expiră singur |

## Capturi RabbitMQ

Capturate pe 14.12.2026, cu ambele instanțe pornite (:8000 și :8001), 3 emailuri în coadă fără worker pornit și un
mesaj invalid respins de worker.

**Cozile:** cele două cozi temporare `amq.gen-…` (Excl, câte una per instanță, Exercițiul 3), coada de comenzi
`upwatch.email` (durabilă, cu DLX, 3 mesaje care așteaptă workerul) și coada de mesaje moarte `upwatch.email.dead` (1 mesaj).

![Cozile](screenshots/08-rabbitmq-queues.png)

**Exchange-urile:** `upwatch.events` (fanout, evenimentele) și `upwatch.dead-letter` (fanout, mesajele respinse).

![Exchange-urile](screenshots/09-rabbitmq-exchanges.png)

**Exchange-ul fanout `upwatch.events`:** două bindings, câte o coadă pentru fiecare instanță.

![Bindings upwatch.events](screenshots/10-rabbitmq-fanout-bindings.png)

**Coada de comenzi `upwatch.email`:** durabilă, `x-dead-letter-exchange: upwatch.dead-letter`, 3 mesaje persistente, 0 consumatori.

![Coada upwatch.email](screenshots/11-rabbitmq-email-queue.png)

**DLQ `upwatch.email.dead`:** mesajul pe care workerul l-a respins (`nack`, fără requeue), păstrat pentru analiză.

![Coada upwatch.email.dead](screenshots/12-rabbitmq-dead-letter-queue.png)
