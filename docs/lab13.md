# Laborator 13: evenimente, Message Queue și Publish/Subscribe

## 1. Publish/Subscribe in-process (Exercițiul 1)

**Evenimentele** (timpul trecut, descriu un fapt): `subscription_changed`, `credit_pack_bought`, `plan_updated`
([billing/events.py](../billing/events.py)). `BillingService` le publică după commit și nu știe cine le ascultă.

| Consumator | Prioritate | Responsabilitate |
|---|---|---|
| cache ([config/receivers.py](../config/receivers.py)) | 1 | golește abonamentul clientului / catalogul de planuri din cache |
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

_De completat._

## 4. Message Queue vs. Publish/Subscribe

_De completat după Exercițiul 3._

## Capturi RabbitMQ

_De adăugat: Queues (`upwatch.email`, `upwatch.email.dead`), Exchanges (`upwatch.dead-letter`, exchange-ul fanout)._
