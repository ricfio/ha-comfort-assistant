# Task: Riorganizzazione della Strategia di Configurazione e della Struttura Device (Comfort Assistant)

## 🎯 Obiettivo

Riorganizzare gradualmente la strategia di configurazione dell'integrazione Comfort Assistant, partendo dalla richiesta centrale: **rilevare automaticamente i sensori di temperatura e umidità di ogni area e proporli precompilati nella finestra di configurazione**, insieme agli altri sensori (finestra, riscaldamento, raffrescamento, deumidificazione, CO₂, presenza), dando così all'utente la possibilità di visualizzarli, verificarli, confermarli o modificarli.

Il lavoro è suddiviso in **9 fasi indipendenti e ordinate**, da eseguire **una per sessione**, in modo da iniziare e proseguire gradualmente. Ogni fase è autonomamente consegnabile.

---

## 🧭 Modalità di Lavoro (regole operative per l'agente)

1. **Leggi prima** [AGENTS.md](../../AGENTS.md) (fonte unica di verità) e questo prompt per intero.
2. Partì dalla **prima fase non ancora spuntata** nella sezione "📈 Stato di Avanzamento". Se una fase è segnata come parziale, riprendi da dove indicato nelle note.
3. **Una fase per sessione**: implementala, testala, poi **fermati e attendi la verifica dell'utente** prima di passare alla fase successiva.
4. Al termine di ogni fase:
   - esegui i test più piccoli e rilevanti per i file toccati, poi `make test` e `make lint` completi;
   - **spunta la casella** della fase nella sezione "Stato di Avanzamento" e aggiungi una riga di nota (fase, data, breve descrizione di quanto fatto);
   - suggerisci il messaggio di commit Conventional indicato nella fase (**senza mai eseguire `git commit` né `git add`**, come da AGENTS.md).
5. **Non estendere lo scope**: se emergono problemi fuori dalla fase corrente, segnalarli nella sezione "⚖️ Decisioni Aperte" o verbalmente, senza risolverli autonomamente.
6. Vincoli di AGENTS.md sempre validi: una sola config entry per installazione; unique_id esistenti **mai** rimossi/rinominati senza approvazione esplicita; traduzioni `en` e `it` sempre sincronizzate; mai stringhe user-facing hardcoded; non modificare le dashboard.

### Decisioni di architettura pregresse (vincolanti)

- **Nessuna aggregazione a livello Group per alerts/advice**: vedi `area_advise_refactoring.prompt.md`. `ComfortGroupStatusSensor` è già stato rimosso; non reintrodurre aggregazioni di azioni a livello casa. I soli sensori group esistenti sono le metriche aggregate (temperatura, umidità, umidità assoluta, dew point).
- **Pattern per sensori opzionali per area**: vedi `co2_sensor_integration.prompt.md` (config flow step + parsing in `helpers.py` + campo in `AreaComfortData` + entità dedicata). La Fase 1 segue esattamente quel pattern.
- Il motore (`engine.py`) e le psicrometrie restano **puri** (nessuna dipendenza da Home Assistant); il coordinator orchestra, le entità espongono stato.

---

## 📋 Stato Attuale e Analisi

### Come funziona oggi

**Dialog 1** (`ComfortConfigFlow.async_step_user` in [config_flow.py](../../custom_components/comfort/config_flow.py)): nome raggruppamento, weather (obbligatoria), sensore temperatura esterna (opzionale), umidità esterna (opzionale), aree del raggruppamento (multi-select opzionale).

**Dialog 2** (`async_step_area`, ripetuta in sequenza per ogni area selezionata): finestra / riscaldamento / raffrescamento / deumidificazione / CO₂ / presenza — tutte opzionali, tutte con `EntitySelector`.

**Temperatura e umidità interne: mai chieste.** Il coordinator le deduce in `coordinator.py` (metodo `_async_update_areas`):

```python
temperature_entity_id=getattr(area, "temperature_entity_id", None) or f"sensor.{area_slug}_temperature"
humidity_entity_id=getattr(area, "humidity_entity_id", None) or f"sensor.{area_slug}_humidity"
```

Dettaglio decisivo: il progetto gira su **Home Assistant 2024.8** (vedi `.venv`), dove `AreaEntry` **non ha** gli attributi `temperature_entity_id`/`humidity_entity_id` (introdotti in versioni successive). Il `getattr` ritorna quindi sempre `None` e l'unica "rilevazione" reale è il **guess sul nome** `sensor.<slug>_temperature`. Se i sensori reali non seguono quello schema esatto, l'area resta `unknown` per sempre, e non c'è modo di correggerla dall'UI. **La rilevazione è invisibile, non verificabile e non modificabile.**

**Struttura risultante**: entry titolata col nome del raggruppamento; device "Indoor Comfort" è anche il device radice (identifiers = `entry_id`, vedi `entities/group/base.py`); le 10 soglie (4 temperatura, 4 umidità, 2 ventilazione, vedi `THRESHOLD_DEFINITIONS` in [number.py](../../custom_components/comfort/number.py)) sono number entity su Indoor Comfort; i device "Area X Comfort" sono figli di Indoor (`via_device`); ma "Outdoor Comfort" è un device radice **separato** (`via_device: None` in `entities/outdoor/base.py`), quindi fuori dalla gerarchia.

### 🚨 Criticità individuate

1. **Rilevazione invisibile e fragile** — solo guess sul nome su HA 2024.8; nessuna visibilità né correzione via UI (il punto centrale di questo task).
2. **Doppio coordinator**: `sensor.py` e `number.py` creano ciascuno il proprio `ComfortDataUpdateCoordinator` e chiamano `async_setup()` → listener duplicati e doppio ricalcolo completo a ogni variazione di stato.
3. **Doppia notifica e nessun debounce**: `_async_update_data` chiama `async_set_updated_data` al suo interno (e il base class la richiama); il listener `_handle_state_change` lancia `_async_update_data` direttamente per ogni evento, senza coalescing → ricalcoli concorrenti su variazioni ravvicinate.
4. **Bug wipe override**: salvando le opzioni **senza aree**, tutti gli override per-area vengono azzerati (`if k in []` nel ramo senza aree di `async_step_init` del Options Flow — sembra un refuso; nel ramo con aree il filtro è corretto: `if k in self._selected_areas`).
5. **Weather hardcoded**: il fallback dei sensori outdoor punta sempre a `weather.forecast_home` (`_get_outdoor_temperature`, `_get_outdoor_humidity`, `async_added_to_hass` in `entities/outdoor/base.py`), ignorando la weather configurata.
6. **Group sensor fragili**: leggono `sensor.comfort_<slug>_*` con entity_id costruito (native_value in `entities/group/base.py`) → si rompono se l'utente rinomina le entità; il coordinator ha già tutti i dati.
7. **ConfigFlow/OptionsFlow: ~200 righe di copia-incolla** già divergenti (vedi criticità 4).
8. **Override per-area senza UI**: il motore supporta `CONF_OVERRIDES` per stanza (`coordinator._async_update_data`), ma nessun percorso UI li scrive (le soglie number scrivono solo il globale `CONF_THRESHOLDS`).
9. **Schema misto**: `internal.areas` contiene stringhe (aree senza sensori) o dict → parsing con alias legacy in `helpers.parse_area_config`.
10. **UX selettiva**: lasciando vuoto il campo aree si monitora **tutta la casa** (`async_get_target_areas` ritorna tutte le aree se `area_configs` è vuoto), ma l'etichetta non lo dice.

---

## 🛠️ Fasi di Lavoro

### Fase 1 — Config Flow: rilevazione e proposta di temperatura/umidità per area

> **Commit suggerito**: `feat(config): detect and propose per-area temperature/humidity sensors in config flow`

**Obiettivo**: nel dialog per-area del Config Flow, aggiungere due selector opzionali (temperatura, umidità) **precompilati con l'entità rilevata dall'area**, e far sì che il coordinator usi il valore configurato.

**File coinvolti**: `helpers.py`, `config_flow.py`, `coordinator.py`, `const.py`, `translations/en.json`, `translations/it.json`, `tests/test_helpers.py`, `tests/test_config_flow.py`, `tests/test_coordinator.py`.

**Attività**:

1. **Helper di rilevazione** in `helpers.py` (nuova funzione pura-async):
   ```python
   async def async_detect_area_entities(hass, area_id) -> dict[str, str | None]:
       """Rileva i sensori di temperatura e umidità assegnati a un'area (direttamente o via device)."""
   ```
   - Entity registry: `async_entries_for_area(reg, area_id)` → prima entità con `domain == "sensor"` e `original_device_class == "temperature"` (poi `"humidity"`).
   - Considerare anche le entità assegnate all'area **tramite il loro device** (`device_registry`, `device.area_id == area_id`).
   - Nessun fallback al guess qui: la rilevazione restituisce solo entità certamente esistenti nel registry. Così l'entità proposta rispetta **per costruzione** il filtro `EntitySelector(domain="sensor", device_class="temperature")` del form (che filtra proprio su `original_device_class`).
   - Ritorna `{"temperature": entity_id | None, "humidity": entity_id | None}`.

2. **Config Flow** (`ComfortConfigFlow.async_step_area`):
   - Per l'area corrente, chiamare l'helper prima di costruire lo schema; default dei due nuovi campi = entità rilevata, altrimenti `vol.UNDEFINED` (campo vuoto, comunque compilabile manualmente):
     ```python
     vol.Optional("temperature_sensor", default=detected["temperature"] or vol.UNDEFINED): selector.EntitySelector(
         selector.EntitySelectorConfig(domain="sensor", device_class="temperature")
     ),
     vol.Optional("humidity_sensor", default=detected["humidity"] or vol.UNDEFINED): selector.EntitySelector(
         selector.EntitySelectorConfig(domain="sensor", device_class="humidity")
     ),
     ```
   - Ordine dei campi nel form: temperatura, umidità (sono il cuore), poi finestra, riscaldamento, raffrescamento, deumidificazione, CO₂, presenza.
   - Gestione identica agli altri sensori: `if temperature_sensor: map[area_id] = ... else: pop` (stessi dict `_area_*_map`, aggiungendo `_area_temperature_map` e `_area_humidity_map`).
   - **Punto critico**: nell'assemblaggio finale (`if ws or hs or cs or ds or co2_s or ps:` → dict, altrimenti stringa) **includere le nuove chiavi** nella condizione. Un'area con sola temperatura/umidità configurata deve essere salvata come dict, altrimenti le chiavi vengono perse.

3. **Persistenza e parsing**:
   - Chiavi del dict area: `temperature_sensor` e `humidity_sensor` (coerenti con `window_sensor` ecc.).
   - `parse_area_config`: estendere a tupla a 10 elementi, accettando anche gli alias legacy `temperature`/`humidity`.
   - `async_get_target_areas`: propagare i due nuovi valori.
   - `const.py`: eventuali nuove costanti (`CONF_AREA_TEMPERATURE_SENSOR = "temperature_sensor"`, `CONF_AREA_HUMIDITY_SENSOR = "humidity_sensor"`) e riuso nei literal.

4. **Coordinator** (`_async_update_areas`): ordine di risoluzione per `temperature_entity_id`/`humidity_entity_id`:
   ```python
   temperature_entity_id = configured_temperature_sensor
       or getattr(area, "temperature_entity_id", None)   # forward-compat con HA futuri
       or f"sensor.{area_slug}_temperature"               # guess attuale, solo per entry preesistenti
   ```
   Stesso per l'umidità. Nessuna nuova logica di tracking: `_setup_listeners` già traccia questi entity_id.

5. **Traduzioni** (`en.json` + `it.json`, sempre sincronizzate): etichette dei due campi (`steps.area.data.temperature_sensor` / `humidity_sensor`) e descrizione per campo via `data_description` (es. "Rilevata automaticamente dall'area {area_name}" — supportato da HA 2024.8), per distinguere la proposta automatica da una scelta dell'utente.

6. **Test**:
   - `test_helpers`: parsing delle nuove chiavi (dict, alias legacy, stringa pura → `None`); helper di rilevazione (entità assegnata direttamente e via device).
   - `test_config_flow`: prefill con entità rilevata; persistenza nel dict area; area con solo temperatura/umidità salvata come dict e non come stringa; nessuna rilevazione → campi vuoti e comportamento invariato.
   - `test_coordinator`: chiave configurata vince sul guess; chiave assente → fallback identico a oggi (backward compat).

**Compatibilità**: chiavi nuove opzionali; le entry esistenti senza quelle chiavi mantengono il comportamento attuale (nessuna migrazione, nessun bump di `VERSION`).

**Criteri di accettazione**:
- [ ] Il dialog per-area propone temperatura e umidità rilevate, modificabili, insieme agli altri 6 sensori.
- [ ] L'area con solo temperatura/umidità configurata viene persistita correttamente.
- [ ] Il coordinator usa il valore configurato con priorità sul guess.
- [ ] Traduzioni en+it allineate; nessuna stringa hardcoded.
- [ ] `make test` e `make lint` passano.

---

### Fase 2 — Options Flow: stessi campi precompilati + fix wipe override

> **Commit suggerito**: `fix(config): prefill per-area temperature/humidity in options flow and preserve overrides`

**Obiettivo**: portare gli stessi due campi (prefill + persistenza) nell'`async_step_area` del `ComfortOptionsFlow`, e correggere il bug del wipe degli override. Senza questa fase la UX sarebbe incoerente: il Config Flow chiede i sensori ma l'Options Flow non permette di correggerli.

**Attività**:
1. In `ComfortOptionsFlow`: stessa estensione della Fase 1 (map, schema, assemblaggio dict con le nuove chiavi nella condizione). Default: se l'area ha già un sensore configurato, mostrare quello; altrimenti proporre la rilevazione automatica (stesso helper).
2. Correggere il ramo senza aree di `async_step_init`: `if k in []` → filtrare gli override coerentemente con il ramo con aree (in pratica: senza aree non ci sono aree da preservare — decidere con l'utente se azzerare o mantenere gli override esistenti; vedi Decisioni Aperte).
3. Test: options flow con prefill; entry esistente senza chiavi nuove → proposta automatica; il fix del wipe coperto da test di regressione.

**Criteri di accettazione**:
- [ ] L'Options Flow propone/modifica temperatura e umidità per area come il Config Flow.
- [ ] Il salvataggio delle opzioni non azzera più gli override silenziosamente.
- [ ] `make test` e `make lint` passano.

---

### Fase 3 — Fix rapidi: weather fallback configurato + etichetta aree

> **Commit suggerito**: `fix(outdoor): use configured weather entity as fallback instead of hardcoded forecast_home`

**Attività**:
1. In `entities/outdoor/base.py`: i tre punti che puntano a `weather.forecast_home` (`_get_outdoor_temperature`, `_get_outdoor_humidity`, `async_added_to_hass`) devono usare la weather **configurata** (passata dal setup / dal coordinator), con `weather.forecast_home` solo come default esplicito a monte, non hardcoded nei metodi.
2. Etichetta del campo aree in entrambi i flussi e in entrambe le lingue: chiarire che lasciando vuoto verranno monitorate **tutte** le aree (criticità 10).
3. Test: fallback sulla weather configurata quando i sensori esterni mancano; etichette presenti in en+it.

**Criteri di accettazione**:
- [ ] Nessun `weather.forecast_home` hardcoded nei metodi di lettura.
- [ ] Comportamento utente configurabile e documentato nell'etichetta.
- [ ] `make test` e `make lint` passano.

---

### Fase 4 — Un solo coordinator condiviso + debounce

> **Commit suggerito**: `refactor(coordinator): share a single coordinator per entry and add refresh debouncing`

**Obiettivo**: eliminare il doppio coordinator (criticità 2) e il doppio ricalcolo/notifica (criticità 3).

**Attività**:
1. In `__init__.py` (`async_setup_entry`): creare **un** `ComfortDataUpdateCoordinator` per entry e memorizzarlo in `hass.data[DOMAIN][entry.entry_id]["coordinator"]` (pattern HA standard). `sensor.py` e `number.py` lo recuperano da lì invece di crearne uno ciascuno. Prevedere il recupero con ritorno `None` sicuro.
2. In `coordinator.py`:
   - `_async_update_data` **non** deve chiamare `async_set_updated_data` al suo interno (il base class lo fa dopo il return) → doppia notifica a ogni update.
   - `_handle_state_change` deve usare `async_request_refresh` (che fa coalescing/debounce) invece di lanciare `_async_update_data` direttamente via task.
3. Verificare che il write path delle soglie (`number.py` → `async_update_entry` → reload dell'intera entry) continui a funzionare; se il reload integrale risulta pesante, segnalarlo nelle Decisioni Aperte (non cambiare il comportamento in questa fase).
4. Test: un solo insieme di listener per entry; una sola notifica ai listener per update; i number aggiornano e le entità ricevono il nuovo valore.

**Criteri di accettazione**:
- [ ] Una sola istanza di coordinator per config entry (verificabile nei test contando i setup dei listener).
- [ ] Nessuna doppia notifica; aggiornamenti coalescati.
- [ ] `make test` e `make lint` passano.

---

### Fase 5 — Group sensor dal coordinator

> **Commit suggerito**: `refactor(group): read aggregated values from coordinator instead of entity_id scraping`

**Obiettivo**: eliminare la dipendenza dei sensori group dagli entity_id costruiti (criticità 6). Niente nuove aggregazioni di alerts/advice (vincolo delle decisioni pregresse): si toccano solo le 4 metriche aggregate esistenti.

**Attività**:
1. `entities/group/base.py`: calcolare le medie da `coordinator.data` (temperatura, umidità, umidità assoluta, dew point per area) invece di leggere `sensor.comfort_<slug>_*` da `hass.states`; eliminare il tracking per entity_id costruito a favore di `CoordinatorEntity` o listener del coordinator.
2. I group sensor ricevono il coordinator condiviso (dipende dalla Fase 4) e la lista degli `area_id`/slug invece di costruire entity_id.
3. Test: media corretta con dati del coordinator; entità area rinominate non rompono più i group sensor; caso con aree senza dati.

**Criteri di accettazione**:
- [ ] Nessun entity_id costruito per lettura dati nei group sensor.
- [ ] Valori aggregati invariati per l'utente (nessuna differenza funzionale).
- [ ] `make test` e `make lint` passano.

---

### Fase 6 — Gerarchia device: radice col nome del raggruppamento

> **Commit suggerito**: `feat(devices): add grouping-named root device and consistent device hierarchy`

**Obiettivo**: far coincidere la struttura reale con il modello mentale: entry → device radice col nome del raggruppamento → figli "Indoor Comfort" e "Outdoor Comfort" (e le aree figlie di Indoor).

**Attività**:
1. In `__init__.py` (`async_setup_entry`): creare esplicitamente il device radice via device registry (`async_get_or_create` con `config_entry_id`, `identifiers={(DOMAIN, entry.entry_id)}`, `name=entry.title`) — il device attualmente identificato da `entry_id` (che oggi si chiama "Indoor Comfort") **diventa** la radice e viene rinominato col nome del raggruppamento.
2. `entities/group/base.py` e `number.py`: spostare group sensor e soglie su un nuovo device con `identifiers={(DOMAIN, f"{entry_id}_indoor")}`, nome "Indoor Comfort", `via_device=(DOMAIN, entry_id)`.
3. `entities/outdoor/base.py`: aggiungere `via_device=(DOMAIN, entry_id)` alla radice (identifier invariato).
4. `entities/area/base.py`: `via_device` → `(DOMAIN, f"{entry_id}_indoor")` (le aree restano figlie di Indoor; alternativa: figlie dirette della radice — vedi Decisioni Aperte).
5. **Vincolo di migrazione**: gli `unique_id` delle entità **non cambiano** → le entità vengono semplicemente ri-agganciate ai nuovi device; nessuna entità rimossa o rinominata; il vecchio device `entry_id` resta in registry come radice (stesso identifier). Verificare in test che gli unique_id generati siano invariati.

**Criteri di accettazione**:
- [ ] La scheda dell'integrazione mostra la gerarchia: radice (nome raggruppamento) → Indoor, Outdoor; aree sotto Indoor.
- [ ] Nessun unique_id di entità modificato.
- [ ] `make test` e `make lint` passano.

---

### Fase 7 — Mixin comune Config/Options Flow

> **Commit suggerito**: `refactor(config): extract shared flow mixin for config and options flows`

**Obiettivo**: eliminare le ~200 righe di copia-incolla tra `ComfortConfigFlow` e `ComfortOptionsFlow` (criticità 7), causa del bug del wipe (criticità 4).

**Attività**:
1. Estrarre un mixin (o base class) condiviso con la logica dello step per-area: costruzione schema (con prefill rilevato), gestione mappe `_area_*`, assemblaggio finale dei dict area, validazione weather. Le due classi condivideranno il comportamento; differiranno solo per la sorgente dati (entry esistente vs nuova) e i tipi di ritorno.
2. Mantenere invariati `step_id`, chiavi di traduzione e comportamento dal punto di vista utente.
3. Test esistenti di `test_config_flow.py` devono passare **senza modifiche** ai test (prova di equivalenza comportamentale); aggiungere test solo per eventuali gap.

**Criteri di accettazione**:
- [ ] Nessuna duplicazione della logica per-area tra i due flow.
- [ ] I test esistenti passano invariati.
- [ ] `make test` e `make lint` passano.

---

### Fase 8 — Soglie per-area (number CONFIG su device Area)

> **Commit suggerito**: `feat(number): add per-area threshold override entities`

**Obiettivo**: dare una UI agli override per-area (criticità 8), coerentemente col principio "tutto verificabile e modificabile dall'UI".

**Attività**:
1. Per ogni device "Area X Comfort", creare number con `entity_category = EntityCategory.CONFIG` per i soli parametri sensati per stanza: min/max comfortable temperatura, min/max comfortable umidità, mold_medium, mold_high (+6 entità per area). I valori scrivono su `CONF_OVERRIDES[area_id][category][key]` (persistiti nelle options come già fa il numero globale in `async_set_native_value`).
2. Risoluzione già presente nel coordinator (`room_overrides` con fallback sulle soglie globali): verificarla e testarla a fondo; non duplicare logica.
3. `unique_id` tipo `{entry_id}_{area_slug}_threshold_{category}_{key}`; traduzioni en+it per i nuovi `translation_key`.
4. Le soglie globali restano su Indoor Comfort, invariate.
5. Test: scrittura override per-area → il motore valuta l'area con la soglia per-area e le altre con la globale; assenza di override → default globale; persistenza nelle options.

**Criteri di accettazione**:
- [ ] Ogni area espone i propri number di soglia sul proprio device.
- [ ] Gli override incidono solo sull'area di competenza.
- [ ] Traduzioni en+it allineate.
- [ ] `make test` e `make lint` passano.

---

### Fase 9 — Schema uniforme + rimozione guess cieco + VERSION 2

> **Commit suggerito**: `refactor(config): uniform area schema, drop name-based guess, bump flow version with migration`
> ⚠️ Fase più invasiva: eseguirla per ultima, quando le entry esistenti hanno già le chiavi nuove (dopo un ragionevole periodo di uso delle Fasi 1-2).

**Attività**:
1. `internal.areas` **sempre** lista di dict con `area_id` (+ chiavi sensore solo se valorizzate); eliminare il supporto delle stringhe pure in `parse_area_config` dopo la migrazione (criticità 9).
2. Rimuovere il guess cieco `sensor.<slug>_temperature` dal coordinator: risoluzione = chiave configurata → attributi dell'area (se la versione HA li supporta) → nessuna entità (stato `unknown` consapevole). A questo punto la rilevazione è sempre passata dal config flow (criticità 1 chiusa del tutto).
3. Bump `VERSION = 2` in `ComfortConfigFlow` con `async_migrate_entry` in `__init__.py`: converte le aree stringa in dict; entry senza chiavi temperatura/umidità le lascia assenti (comportamento = attributi area/unknown, nessun guess).
4. YAML: valutare il deprecamento del supporto YAML o allinearlo al nuovo schema (vedi Decisioni Aperte); in caso di modifica, aggiornare `helpers.async_get_target_areas` di conseguenza.
5. Test di migrazione: entry v1 con aree stringa → v2 con dict; unique_id delle entità invariati dopo migrazione.

**Criteri di accettazione**:
- [ ] Schema aree uniforme; migrazione v1→v2 funzionante.
- [ ] Nessun guess cieco residuo nel coordinator.
- [ ] `make test` e `make lint` passano.

---

## 📈 Stato di Avanzamento

> L'agente aggiorna questa sezione al termine di ogni fase: spunta la casella e aggiunge una riga di nota (data + sintesi). L'utente verifica prima di autorizzare la fase successiva.

- [x] Fase 1 — Config Flow: rilevazione e proposta di temperatura/umidità per area — _(completata il 2026-09-24)_
- [x] Fase 2 — Options Flow: stessi campi precompilati + fix wipe override — _(completata il 2026-09-24, ridimensionata e confermata dall'utente)_
- [x] Fase 3 — Weather fallback configurato + etichetta aree — _(completata il 2026-09-24)_
- [x] Fase 4 — Un solo coordinator condiviso + debounce — _(completata il 2026-09-24)_
- [x] Fase 5 — Group sensor dal coordinator — _(completata il 2026-09-24)_
- [x] Fase 6 — Gerarchia device: radice col nome del raggruppamento — _(completata il 2026-09-24)_
- [x] Fase 7 — Mixin comune Config/Options Flow — _(completata il 2026-09-24)_
- [x] Fase 8 — Soglie per-area (number CONFIG su device Area) — _(completata il 2026-09-25)_
- [x] Fase 9 — Schema uniforme + rimozione guess cieco + VERSION 2 — _(completata il 2026-09-25)_

### Note di avanzamento

- **2026-09-24 — Fase 1 completata.** Aggiunto `async_detect_area_entities` in `helpers.py`: rileva i sensori temperatura/umidità di un'area con priorità (1) sensore assegnato all'area nel registry aree, (2) prima entità `sensor` con `original_device_class` corrisposto assegnata direttamente all'area, (3) la stessa via device; restituisce solo entità certamente presenti nell'entity registry. Il passo `area` del config flow precompila i due campi con l'entità rilevata (un sensore già configurato vince sul rilevato; comportamento condiviso col reconfigure). Coordinator: catena di risoluzione configurato → attributi area del registry (inizialmente con guess sul nome, rimosso in revisione, vedi sotto). Alias legacy `temperature`/`humidity` accettati in `parse_area_config`. `data_description` aggiornate in en+it. Test nuovi: rilevazione (nessun sensore, diretta/via device, assegnazione area), prefill e persistenza nel flow, priorità della catena nel coordinator. `make test` (78 alla consegna) e `make lint` passano.
  - **Adattamento vs specifica**: il progetto ora gira su HA 2025.3.4 (commit 717553b), dove `AreaEntry` ha `temperature_entity_id`/`humidity_entity_id`: la rilevazione li usa come fonte prioritaria e il gradino intermedio del coordinator è attivo (la specifica era scritta per HA 2024.8, dove quel gradino era solo forward-compat).
  - **Nota per la Fase 2**: dal commit 651836b l'Options Flow gestisce solo soglie globali e override per-area; i sensori per-area si modificano tramite il passo reconfigure del config flow (stesso codice del prefill). La fase va ridimensionata alla verifica che il vecchio bug del wipe override sia coperto dal redesign (sembra strutturalmente risolto: `_async_finish` ricostruisce gli override solo dalle aree selezionate). Da confermare con l'utente.
  - **Revisione post-verifica (2026-09-24, su richiesta dell'utente)**: il sensore finestra è pre-rilevato dallo stesso helper (`binary_sensor` con `original_device_class` `window`, poi `opening`; door/garage_door/motion/occupancy mai proposti — tipologia certa, nessun matching sul nome). Il guess sul nome è stato rimosso del tutto dal coordinator e dalle descrizioni (anticipa l'attività 2 della Fase 9): catena finale configurato → sensore assegnato all'area nel registry aree → `unknown`. Corretto inoltre il "Translation error: UNCLOSED_TAG" nelle riconfigurazioni (le parentesi angolari nelle `data_description` vengono parse come tag dal frontend; nessun `<` residuo, aggiunto guard `tests/test_translations.py`). `make test` (81) e `make lint` passano.
- **2026-09-24 — Fase 2 completata (ridimensionata, confermata dall'utente).** Il redesign del commit 651836b ha reso obsoleta l'attività originale: i sensori per-area restano modificabili **solo** dal passo reconfigure del config flow (decisione utente; niente campi sensore in ⚙️ Opzioni, che resta solo soglie globali + override per-area). Il vecchio bug del wipe override (`if k in []` nel ramo senza aree del vecchio `async_step_init`, eliminato dal redesign) è stato verificato risolto strutturalmente: il passo `overrides` pre-seleziona le aree con override esistenti, i form per-area pre-compilano i valori, `_async_finish` ricostruisce solo da aree selezionate e configurate — un override si perde solo per deselezione/cancellazione esplicita. Decisione utente sugli override orfani: **cancellare** al salvataggio (comportamento attuale, nessuna modifica al codice). Aggiunti 5 test di regressione in `tests/test_config_flow.py`: conservazione a identità con click-through senza modifiche; deselezione totale esplicita; entry senza aree con override stale azzerati (senza passo overrides); override di aree rimosse via reconfigure puliti al salvataggio; reconfigure che propone i sensori rilevati per aree senza chiavi configurate. `make test` (86) e `make lint` passano. Commit suggerito aggiornato (l'originale `fix(config): prefill per-area temperature/humidity in options flow...` non è più applicabile): `test(config): regression coverage for options-flow override preservation and reconfigure detection`.
- **2026-09-24 — Fase 3 completata.** Le entità outdoor leggono e tracciano la weather **configurata**: `sensor.py` risolve `weather_entity` dalla configurazione outdoor (`DEFAULT_WEATHER_ENTITY` solo lì, default esplicito a monte) e lo passa alle 4 entità; `entities/outdoor/base.py` riceve `weather_entity` e i tre punti che puntavano a `weather.forecast_home` (lettura temperatura, lettura umidità, tracking in `async_added_to_hass`) usano `self._weather_entity`, con guard su lista di tracking vuota (come il coordinator, che già usava la weather configurata e non è stato toccato). Etichette: `data_description` della weather allineata en/it e documentata come fallback per temperatura/umidità esterne; anche i campi temperatura/umidità esterne documentano il fallback alla weather configurata; il campo aree ora esplicita "lascia vuoto per **monitorare** tutte le aree" in en+it. Il redesign del 651836b ha ridotto l'attività "entrambi i flussi" al solo config flow: il campo aree esiste solo nel passo user/reconfigure; il campo aree dell'options flow (passo overrides) riguarda gli override ed era già correttamente etichettato. Aggiornata la riga "Weather base" di `AGENTS.md` (fonte unica di verità) e corretti due typo preesistenti in it ("Entitá"→"Entità", "confronto con umidità esterna"→"interna"). Test (+5): fallback e priorità sensore dedicato > weather configurata, nessun fallback senza weather configurata (`test_entities.py`); integrazione completa con weather custom che ignora `weather.forecast_home` e la traccia agli aggiornamenti di stato (`test_integration.py`); guard sulla sincronizzazione delle chiavi en/it (`test_translations.py`). `make test` (91) e `make lint` passano. Commit suggerito: `fix(outdoor): use configured weather entity as fallback instead of hardcoded forecast_home`.
- **2026-09-24 — Fase 4 completata.** Un solo `ComfortDataUpdateCoordinator` per entry, creato in `async_setup_entry` con config fusa `{**entry.data, **entry.options}`, salvato in `hass.data[DOMAIN][entry.entry_id]["coordinator"]` e ritirato in `async_unload_entry` (pop + `async_shutdown`); `sensor.py`/`number.py` lo recuperano tramite `async_get_shared_coordinator` (`coordinator.py`; recupero "None sicuro", fallback con coordinator locale solo fuori dal setup dell'integrazione). Stesso pattern per i platform YAML (coordinator condiviso salvato sotto la nuova costante `YAML_ENTRY_ID` = "comfort_yaml", con `async_register_shutdown` allo stop di HA perché senza entry non esiste unload). In `coordinator.py`: `_async_update_data` non chiama più `async_set_updated_data` (assegnazione dati e notifica una sola volta dal base class); `async_setup` termina con `async_refresh()`; `_handle_state_change` usa `async_request_refresh` (debouncer: prima richiesta immediata, le successive entro il cooldown di 10 s coalescono in un solo refresh differito); override di `async_shutdown` che rimuove i tracker di stato — senza, ogni reload lasciava il vecchio coordinator in ascolto per sempre (stessa classe di difetto della criticità 2, reso visibile proprio dal coordinator condiviso). Write path delle soglie verificato invariato (`test_number.py` esistente passa: write → options → reload integrale, già tracciato in Decisioni Aperte). Test (+5 in `test_integration.py`): conteggio dei setup dei listener (una sola registrazione per entry e una per setup YAML), una sola notifica ai listener per refresh (via cambio di stato e via `async_refresh` diretto — con il vecchio codice erano 2), coalescing di 3 cambi ravvicinati (1 refresh immediato che legge l'ultimo valore + 1 differito a fine cooldown), unload che ritira il coordinator (nessun refresh su cambio di stato post-unload, reload con coordinator nuovo che legge il valore aggiornato). Nota comportamento: il setup delle entità (`CoordinatorEntity.async_update` al `async_add_entities`) arma il cooldown del debouncer, quindi il primo cambio di stato dopo l'avvio è differito di fino a 10 s (comportamento standard HA, identico a ogni integrazione con CoordinatorEntity). `make test` (96) e `make lint` passano. Commit suggerito: `refactor(coordinator): share a single coordinator per entry and add refresh debouncing`.
- **2026-09-24 — Fase 6 completata.** Gerarchia device allineata al modello mentale: radice col nome del raggruppamento → "Indoor Comfort" e "Outdoor Comfort" → aree sotto Indoor. In `async_setup_entry` (`__init__.py`) la radice è creata esplicitamente via device registry (`config_entry_id=entry.entry_id`, `identifiers={(DOMAIN, entry_id)}`, `name=entry.title`, model "Comfort Engine") e — adattamento necessario — anche l'indoor device viene creato esplicitamente subito dopo (`identifiers={(DOMAIN, f"{entry_id}_indoor")}`, `via_device` → radice): l'entity platform risolve `via_device` una sola volta, al momento della registrazione dell'entità, e l'indoor device creato dai group sensor (registrati per ultimi nel platform sensor) arrivava dopo le entità area, che restavano orfane di link. Group sensor e soglie (`entities/group/base.py`, `number.py`) sono ora sul device indoor (`identifiers={(DOMAIN, f"{entry_id}_indoor")}`, `via_device` → radice); outdoor (`entities/outdoor/base.py`) ha `via_device` → radice (identifier invariato); le aree (`entities/area/base.py`) hanno `via_device` → indoor (proposta: figlie di Indoor, vedi Decisioni Aperte per l'alternativa piatta). Migration: unique_id invariati (verificati in test per group, outdoor, area e soglie; friendly name invariati perché l'indoor device mantiene il nome "Indoor Comfort"); il vecchio device `entry_id` resta in registry come radice, rinominato col nome del raggruppamento da `async_get_or_create` (il registry aggiorna il `name` su device esistente). YAML: il device registry di questa versione HA richiede un `config_entry_id` esistente e l'entity platform ignora `device_info` senza config entry (nessun device registrabile per piattaforme YAML, come prima), quindi nessuna creazione esplicita in `async_setup`; i `device_info` YAML restano invariati. Test (+2 in `test_integration.py`): gerarchia completa (radice "Home" → indoor/outdoor → area sotto indoor, unique_id invariati) e migrazione (device preesistente "Indoor Comfort" → rinominato radice con lo stesso identifier, indoor figlio separato). `make test` (104) e `make lint` passano. Commit suggerito: `feat(devices): add grouping-named root device and consistent device hierarchy`.
- **2026-09-24 — Fase 7 completata.** Estratto `AreaStepMixin` in nuovo modulo `flow_mixin.py` (per evitare l'import circolare config_flow ⇄ options_flow che nasceva mettendo il mixin in config_flow): il mixin incapsula il pattern comune dello step per-area (iterazione su `_selected_areas` con `_area_index`, raccolta dei campi non vuoti, storage/pulizia per area, costruzione schema con default, placeholder `area_name`, chiamata a `_async_finish`). Le due classi implementano le differenze via 5 hook astratti: `_area_fields` (definizioni campo+selettore: `_AREA_SENSOR_SELECTORS` vs `_OVERRIDE_FIELD_SELECTORS`, nuove costanti moduli in options_flow), `_async_get_area_defaults` (rilevazione config flow vs override esistenti), `_get_area_name`, `_set_area_data`/`_pop_area_data` (dict piatto `_area_sensors` vs conversione in nested `_overrides` per il formato `{category: {key: value}}`). Unico adattamento sottile: la raccolta dei campi usa `is not None` invece del truthy check dell'originale config flow — verificato equivalente (voluptuous rimuove le chiavi con default UNDEFINED dall'input validato e i valid entity_id non sono mai falsy). I test esistenti di `test_config_flow.py` (16) passano **senza modifiche** (prova di equivalenza comportamentale). `make test` (183) e `make lint` passano sui file toccati (i 7 errori lint residui e 4 test adapter falliti in un run intermedio sono del refactor engine in corso in un'altra sessione, file `engine/`, `test_engine_adapter.py`, `test_engine_purity.py` — fuori scope). Commit suggerito: `refactor(config): extract shared flow mixin for config and options flows`.
- **2026-09-25 — Fase 8 completata.** Ogni device "Area X Comfort" espone 6 number con `EntityCategory.CONFIG` (min/max comfortable temperatura, min/max comfortable umidità, mold_medium, mold_high): nuova `ComfortAreaThresholdNumberEntity` (sottoclasse di `ComfortThresholdNumberEntity`) in `number.py`, con `unique_id` `{entry_id}_{area_slug}_threshold_{category}_{key}`, device area condiviso coi sensori tramite il nuovo helper `area_device_info` in `entities/area/base.py`, e `translation_key` **riusati** da quelli globali (nessuna nuova chiave `entity.number`: il nome è identico per scelta, il contesto è il device area). I valori scrivono su `CONF_OVERRIDES[area_id][category][key]` persistiti nelle options; la persistenza (coordinator config fresco + `async_update_entry`) è fattorizzata in `_set_config_value` + helper `_with_nested_value` (dict freschi a ogni livello, nessuna mutazione in place) condiviso col write path globale — comportamento delle soglie globali invariato (test esistente non modificato, solo lookup reso preciso via registry). La risoluzione è centralizzata una sola volta nel coordinator: nuovo metodo pubblico `get_effective_threshold(area_id, category, key)` (override → soglia globale → default), ora usato sia da `_async_update_data` (al posto del merge inline `room_*_conf`, equivalente) sia dal `native_value` dei number (che mostrano quindi il valore effettivo, non solo l'override grezzo). Le soglie globali restano su Indoor Comfort, invariate. **Estensione di scope necessaria (da verificare)**: `_OVERRIDE_FIELDS` dell'options flow esteso alle stesse 6 chiavi (`AREA_THRESHOLD_KEYS` in `number.py`, aggiunti i 2 campi mold al passo area delle opzioni con traduzioni en+it) — senza, il salvataggio delle opzioni azzerava silenziosamente un override mold impostato via number (il flow ricostruisce gli override solo dai campi del form: stessa classe del bug wipe della criticità 4, introdotto da questa fase). Test (+5): risoluzione `get_effective_threshold` (override > globale > default, indipendenza tra aree) e valutazione motore per-area (area con override "cold", altra "comfortable" a parità di temperatura) in `test_coordinator.py`; setup dei 6 number per area (device area, `EntityCategory.CONFIG`, unique_id, valore effettivo senza override) e scrittura via servizio (persistenza nelle options, reload, effetto solo sull'area di competenza) in `test_number.py`; regressione wipe mold in `test_config_flow.py`. Conteggi number aggiornati 10→16 nei 3 test esistenti. `make test` (188) e `make lint` passano. Commit suggerito: `feat(number): add per-area threshold override entities`.
- **2026-09-25 — Fase 9 completata.** Schema aree uniforme e migrazione v1→v2. Nuovo helper `normalize_area_configs(hass, area_configs)` in `helpers.py`: le stringhe legacy (aree senza sensori in v1 e nel vecchio YAML) diventano dict `{area_id: ...}`; una stringa che non corrisponde a un id area viene risolta come **nome** area via registry, così gli YAML configurati per nome continuano a funzionare (i dict passano invariati, copiati). `parse_area_config` non accetta più stringhe (restituisce `(None, {})`; alias legacy `area`/`temperature`/… mantenuti per i dict) e `async_get_target_areas` gestisce solo dict (il fallback per nome resta via chiave `area_name` dei dict). `ComfortConfigFlow.VERSION = 2` con `async_migrate_entry` in `__init__.py`: normalizza `internal.areas` in `data` **e** in `options` (le entry più vecchie tenevano lì l'intera struttura, vedi `_structural_source`); le entry senza chiavi temperatura/umidità restano senza (risoluzione = assegnazione area registry, altrimenti `unknown` consapevole — nessun guess: attività 2 già chiusa nella revisione della Fase 1, qui solo verificata). Downgrade da versione futura rifiutato. **YAML: deciso "mantenere allineato"** — normalizzazione al load in `async_setup` (stessa funzione della migrazione); nessuna deprecazione/rimozione (violerebbe la retrocompatibilità senza richiesta esplicita). Tutti i test entry esistenti (MockConfigEntry default `version=1`) ora esercitano la migrazione implicitamente. Test (+6): `normalize_area_configs` (id, nome, sconosciuta, dict, vuota) e `parse_area_config` che rifiuta le stringhe in `test_helpers.py`; migrazione v1 (stringhe → dict, unique_id invariati), risoluzione per nome, normalizzazione della struttura legacy in options, e YAML per nome normalizzato al load in `test_integration.py`; `test_async_get_target_areas` aggiornato allo schema uniforme (e copertura del fallback per nome via dict); 3 test del coordinator aggiornati (`"bedroom"` nuda → `{"area_id": "bedroom"}`). `make test` (194) e `make lint` passano. Commit suggerito: `refactor(config): uniform area schema, drop name-based guess, bump flow version with migration`.

---

## ⚖️ Decisioni Aperte (da confermare con l'utente prima/durante l'implementazione)

- **Naming delle chiavi**: `temperature_sensor`/`humidity_sensor` (proposta, coerente con `window_sensor`) — confermare.
- **Campo precompilato svuotato dall'utente**: il guess sul nome è stato rimosso (revisione post-verifica Fase 1); l'assenza di chiave significa che il coordinator usa il sensore assegnato all'area nel registry aree, altrimenti `unknown`. Resta da decidere se introdurre un "disabilitato esplicitamente" (valore vuoto persistito che forza l'ignoto anche quando l'area ha un sensore assegnato nel registry).
- **Wipe override senza aree** (Fase 2): **deciso il 2026-09-24 — azzerare**. Al salvataggio delle opzioni gli override le cui aree non risultano configurate (entry senza aree o area rimossa via reconfigure) vengono cancellati: senza aree non hanno effetto e non sono visibili in alcun form; nessuno stato invisibile. Coperto da test di regressione in `tests/test_config_flow.py`.
- **Gerarchia aree** (Fase 6): figlie di "Indoor Comfort" (proposta, migrazione minima) o figlie dirette della radice per una struttura piatta come da modello mentale dell'utente? — *Fase 6 implementata (2026-09-24) con la proposta: aree figlie di "Indoor Comfort" (`via_device` → `{entry_id}_indoor`), come da criteri di accettazione; cambiare in figlie dirette della radice è una modifica di una riga in `entities/area/base.py`, su richiesta.*
- **Soglie per-area** (Fase 8): **deciso il 2026-09-25 — number CONFIG su ogni device area** (la proposta), implementati nella Fase 8. Conseguenza: il passo area dell'Options Flow offre gli stessi 6 parametri (aggiunti mold_medium/mold_high), così un override impostato via number è pre-compilato e preservato al salvataggio.
- **Reload integrale dell'entry** al cambio soglia (oggi ogni write dei number innesca il reload dell'intera entry): lasciare o ottimizzare dopo la Fase 4? Fuori scope se non richiesto.
- **Supporto YAML** (Fase 9): **deciso il 2026-09-25 — mantenere, allineato al nuovo schema** (aree YAML normalizzate al load in `async_setup` con la stessa `normalize_area_configs` della migrazione; le stringhe legacy per id o nome continuano a funzionare). Deprecazione/rimozione restano possibili su richiesta esplicita.
- **Device names localizzati**: i nomi device ("Indoor Comfort" ecc.) sono stringhe letterali in `device_info` (non traducibili su HA 2024.8); mantenerli in inglese o includere il nome del raggruppamento (es. "Casa — Indoor Comfort")?
