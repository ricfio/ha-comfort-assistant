# Task: Refactoring del Sensore Suggerimenti per Area (ComfortAreaAdviceSensor) e Logica di Calcolo

## 🎯 Obiettivo
Rifattorizzare `ComfortAreaAdviceSensor` e la relativa logica di calcolo, spostando la computazione pura in `engine.py`, eliminando lo stato opaco basato su stringa libera (`data.status`) e il dizionario non tipizzato di flag/messaggio (`data.actions`), sostituendoli con un modello dati tipizzato e coerente con quanto già definito per `ComfortAreaAlertsSensor`. Scope iniziale: solo il suggerimento sulla finestra (`window_advice`). L'aggregazione a livello `GroupComfort` è **esplicitamente esclusa** dallo scope dell'integrazione (vedi "Decisioni di Architettura Pregresse").

---

## 📋 Stato Attuale e Problemi da Risolvere

```python
class ComfortAreaAdviceSensor(ComfortAreaBaseSensor):
    @property
    def native_value(self):
        data = self.area_data
        return data.status if data else "unknown"

    @property
    def icon(self):
        data = self.area_data
        return data.icon if data else "mdi:head-lightbulb-outline"

    @property
    def extra_state_attributes(self):
        data = self.area_data
        if not data or not data.actions:
            return {}
        attrs = dict(data.actions)
        attrs.pop("message", None)
        return attrs
```

Problemi:
1. `native_value` restituisce `data.status`, una stringa libera calcolata altrove (probabilmente ancora in linguaggio naturale o comunque non un codice documentato) — nessuno schema garantito.
2. `data.actions` è un dizionario non tipizzato: contiene flag booleani e una chiave `"message"` che viene rimossa a runtime nell'entità. Segno che la logica di composizione del messaggio vive nel posto sbagliato (probabilmente coordinator o entity), e che lo schema degli attributi non è dichiarato da nessuna parte.
3. `icon` legge `data.icon`, quindi l'icona è decisa fuori dall'entità (nel coordinator/engine), violando la separazione "engine calcola dati puri, entity decide la rappresentazione HA".
4. Nessuna funzione pura testabile: tutta la logica di derivazione del suggerimento è nascosta dentro il coordinator, non isolata in `engine.py`.

---

## 🏗️ Decisioni di Architettura Pregresse (vincolanti per questo task)
- **Alerts vs Advice sono concetti separati**: gli *alerts* (`ComfortAreaAlertsSensor`, già rifattorizzato) descrivono la condizione ambientale (`temperature`, `humidity`, `mold_risk`, `ventilation`). L'*advice* descrive l'azione consigliata. Lo stato della finestra e il consiglio ad essa relativo appartengono **esclusivamente** all'advice, mai agli alerts.
- **Nessuna aggregazione a livello Group**: è stato deciso di **non** introdurre `ComfortGroupAlertsSensor` né `ComfortGroupAdviceSensor`. Un'aggregazione di condizioni può avere un senso debole tramite gli helper nativi `group` di Home Assistant (fuori scope per questa integrazione); un'aggregazione di *azioni* locali non ha invece senso semantico, perché un'azione è per definizione legata a un luogo preciso (es. "apri la finestra in cucina" non si compone con "chiudi la finestra in bagno"). `ComfortGroupStatusSensor` va **rimosso** (task separato, non in questo prompt, ma da tenere presente: questo prompt non deve introdurre nuove dipendenze verso quel sensore).
- **Funzioni pure in `engine.py`**, nessuna dipendenza da Home Assistant o dal Coordinator.
- **Codici macchina stabili**, mai stringhe in linguaggio naturale nel codice Python. `ok` indica sempre "nessun suggerimento attivo/nessuna azione necessaria" (mai `none`, per evitare l'ambiguità con il literal Jinja `None` già discussa per gli alerts).
- **`native_value` numerico**: coerentemente con `ComfortAreaAlertsSensor` (`native_value` = count), anche qui il valore nativo deve essere un conteggio, non una stringa di stato libera.

---

## 🧩 Modello Dati Target

### Input necessari (dal coordinator)
- `AreaAlerts.ventilation` (già disponibile, calcolato da `evaluate_area_alerts`): `ok | recommended | required | unknown`.
- Stato osservato della finestra dell'area: `WindowState` — nuovo tipo, **non** derivato dagli alerts.
- Durata dello stato "aperta" corrente (se aperta), per valutare l'apertura prolungata.
- Soglia configurata di durata massima di apertura raccomandata (nuovo parametro di configurazione, es. `window_open_max_duration`, coerente con gli altri `thresholds_conf` già esistenti — verificarne il naming nel modulo di config).

### Tipi (`engine.py`)

```python
class WindowState(StrEnum):
    CLOSED = "closed"
    OPEN = "open"
    UNKNOWN = "unknown"

class WindowAdvice(StrEnum):
    OK = "ok"
    OPEN = "open"
    CLOSE = "close"
    UNKNOWN = "unknown"

@dataclass(frozen=True)
class AreaAdvice:
    window_advice: WindowAdvice

    @property
    def count(self) -> int:
        return int(self.window_advice not in (WindowAdvice.OK, WindowAdvice.UNKNOWN))
```

Il dataclass è scritto per essere **estendibile**: se in futuro si aggiungeranno altri suggerimenti (oltre alla finestra), si aggiungono nuovi campi e si aggiorna `count`, senza cambiare la forma del sensore né la logica del coordinator/entity.

### Attributi del sensore (`extra_state_attributes`)

| Attributo | Valori ammessi |
|---|---|
| `window_advice` | `ok \| open \| close \| unknown` |

Nessun attributo `message`. Nessun flag booleano ridondante (`window_advice` è già l'informazione completa).

### Matrice di calcolo (`window_advice`)

| `ventilation` (da `AreaAlerts`) | `window` (`WindowState`) | Durata apertura | `window_advice` |
|---|---|---|---|
| `recommended` / `required` | `closed` | — | `open` |
| `recommended` / `required` | `open` | — | `ok` |
| `ok` | `open` | ≤ soglia | `ok` |
| `ok` | `open` | > soglia | `close` |
| `ok` | `closed` | — | `ok` |
| uno qualsiasi degli input è `unknown`/mancante | — | — | `unknown` |

---

## 🛠️ Modifiche Dettagliate da Implementare

### 1. Motore di Valutazione (`engine.py`)
- Aggiungere `WindowState`, `WindowAdvice`, `AreaAdvice` come sopra.
- Creare la funzione pura:
  ```python
  def evaluate_area_advice(
      ventilation: Ventilation,
      window_state: WindowState,
      window_open_duration: timedelta | None,
      max_open_duration: timedelta,
  ) -> AreaAdvice: ...
  ```
- Nessuna dipendenza da `homeassistant.*` né dal Coordinator.
- Gestire esplicitamente i casi limite: `window_open_duration is None` mentre `window_state == OPEN` (dato inconsistente) → trattare come `unknown`; durata esattamente uguale alla soglia → definire e documentare se inclusiva o esclusiva (default proposto: superamento stretto, `>`, quindi la soglia stessa è ancora `ok`).
- Isteresi/debounce (opzionale, da valutare): se la durata di apertura oscilla vicino alla soglia, evitare flapping `ok ⇄ close`. Se implementata, deve restare nella funzione pura, con lo stato pregresso passato esplicitamente come parametro (mai letto da uno store nascosto).

### 2. Coordinatore (`coordinator.py`)
- `ComfortDataUpdateCoordinator._async_update_data()` recupera lo stato della finestra dell'area (entità configurata) e calcola la durata dello stato "aperta" corrente.
- Invoca `evaluate_area_advice(...)` usando `area_data.alerts.ventilation` già calcolato in precedenza nello stesso ciclo di update, e assegna il risultato (`AreaAdvice`) ad `area_data.advice`.
- Rimuovere ogni riferimento a `data.status`, `data.actions`, `data.icon` legati all'advice.
- Nessuna logica di valutazione nel coordinator: solo raccolta input e chiamata al motore.

### 3. Entità Sensore Suggerimenti (`entities/area_sensor.py` o file dedicato)
- `ComfortAreaAdviceSensor`:
  - `native_value`: `data.advice.count` (int) se `data` disponibile, altrimenti gestire esplicitamente il caso "coordinator senza dati" (proporre `None`, coerente con le convenzioni HA per stato non disponibile, non la stringa `"unknown"` usata oggi).
  - `extra_state_attributes`: `{"window_advice": data.advice.window_advice.value}` (o dizionario vuoto se `data` non disponibile).
  - `icon`: calcolata nell'entità da una mappa `WindowAdvice → icona` (es. `close`→`mdi:window-closed-variant`, `open`→`mdi:window-open-variant`, `ok`→`mdi:check-circle-outline`, `unknown`→`mdi:help-circle-outline`), **non** letta da `data.icon`.
  - `translation_key` per il nome dell'entità, coerente con la convenzione già usata per `ComfortAreaAlertsSensor`.

### 4. Internazionalizzazione (`translations/en.json` & `translations/it.json`)
- Nome dell'entità `sensor.advice` in entrambe le lingue, allineato.
- Nessuna traduzione dei valori di `window_advice` (stessa convenzione già adottata per gli alerts: i valori degli attributi restano codici non tradotti).

### 5. Test Suite (`tests/`)
- `tests/test_engine.py`, per `evaluate_area_advice`:
  - tutte le combinazioni della matrice sopra (5 righe + casi `unknown`);
  - durata esattamente sulla soglia (verifica del comportamento inclusivo/esclusivo scelto);
  - `window_open_duration is None` con `window_state == OPEN` → `unknown`;
  - `ventilation == unknown` → `window_advice == unknown` indipendentemente dagli altri input;
  - se implementata l'isteresi: nessun flapping tra `ok` e `close` per variazioni minime attorno alla soglia;
  - immutabilità del dataclass e assenza di import da `homeassistant`.
- `tests/test_entities.py` (o `test_coordinator.py`):
  - `ComfortAreaAdviceSensor.native_value` uguale a `count`;
  - `extra_state_attributes` con la sola chiave `window_advice` e valore stringa atteso;
  - icona corretta per ciascun valore di `WindowAdvice`;
  - comportamento quando `area_data` non è disponibile (native_value e attributi coerenti con la scelta fatta al punto 3);
  - coordinator che popola `area_data.advice` chiamando il motore con gli input corretti.

---

## ✅ Criteri di Accettazione
- [ ] Nessuna stringa in lingua naturale presente nel codice sorgente Python.
- [ ] Logica di calcolo del suggerimento completamente isolata in `engine.py` (funzione pura + dataclass immutabile) e testata unitariamente.
- [ ] `native_value` = intero (`count`); attributo `window_advice` con i soli valori dello schema.
- [ ] Nessun attributo `message`, nessun flag booleano ridondante.
- [ ] Icona derivata nell'entità da una mappa esplicita, non da un campo calcolato altrove.
- [ ] Traduzioni `en` e `it` allineate (solo nome entità).
- [ ] Nessuna nuova dipendenza introdotta verso `ComfortGroupStatusSensor` o altre aggregazioni multi-area.
- [ ] Suite di test (`make test`) e controlli di qualità (`make lint`) completati con successo al 100%.

## ⚖️ Decisioni Aperte (da confermare prima o durante l'implementazione)
- Nome esatto del parametro di configurazione per la soglia di apertura finestra (`window_open_max_duration` è una proposta, va verificato contro il naming già in uso in `thresholds_conf`).
- Comportamento sulla soglia esatta (inclusivo vs esclusivo) — proposta: esclusivo (`> soglia` per attivare `close`).
- Se e come implementare l'isteresi sulla durata di apertura, per evitare flapping.
- Valore di `native_value` quando `area_data` non è disponibile: `None` (stato "unavailable"/"unknown" gestito da HA) vs `0` — proposta: `None`, per non far leggere "nessun suggerimento" quando in realtà il dato manca.
