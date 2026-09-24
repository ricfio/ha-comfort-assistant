# Task: Riprogettazione dell'Engine di Comfort — Motore Agnostico con Score 0-100 (Comfort Assistant)

> **Stato del documento: BOZZA 6 — specifica dettagliata delle Fasi 7-9.**
> Questo prompt cresce per iterazioni. Strategia, contratti dati e specifiche delle Fasi 1-6 sono approvate;
> le specifiche delle Fasi 7-9 sono **proposte** in questa bozza e vanno confermate dall'utente
> (comprese le precisazioni tecniche emerse durante la stesura, vedi Note di avanzamento).
> Dopo la conferma inizia l'esecuzione: una fase per sessione.

## 🎯 Obiettivo

Riprogettare interamente la logica di valutazione del comfort in un **engine dedicato, completamente agnostico da Home Assistant**:

- **Input agnostico**: solo valori semplici (numeri, booleani, enum, `timedelta`, `datetime`) — niente oggetti HA, niente `entity_id`, niente `hass`.
- **Output agnostico**: una valutazione completa (score, livelli, allarmi, consigli) esprimibile su qualunque piattaforma.
- **Nuovo output centrale: `score` 0-100** — la misura continua del comfort dell'area, destinata a essere il punto di forza dell'integrazione e il valore che ne decreterà il successo.
- L'engine dovrà considerare **tutti i sensori a disposizione nel miglior modo possibile** (temperatura, umidità, CO₂, finestra, riscaldamento, raffrescamento, deumidificazione, presenza, temperatura/umidità esterne), con basi scientifiche solide e dichiarate.
- Il pipeline di valutazione — oggi disperso tra coordinator ed engine — si sposta **interamente** nel motore puro; il lato Home Assistant si riduce a: leggere stati → chiamare l'engine → pubblicare il risultato.

Il lavoro sarà suddiviso in **fasi indipendenti e ordinate**, una per sessione, come da prassi di questo repository.

---

## 🧭 Strategia di Massa — Le 5 Scelte Fondative

### 1. Un solo contratto: `evaluate(snapshot, config, state) → evaluation`

Tutta la valutazione passa da un **unico punto d'ingresso** puro e deterministico:

```text
AreaSnapshot  ── i valori misurati, agnostici, istantanei
EngineConfig  ── le soglie/i parametri, già uniti e pronti (defaults + options + override per-area)
EngineState   ── la memoria tra le valutazioni (es. esposizione muffa, medie nel tempo)
      │
      ▼
engine.evaluate()  ── funzione pura, zero I/O, zero import HA, datetime passato dall'esterno
      │
      ▼
AreaEvaluation ── score, livello, confidenza, pilastri, allarmi, advice, nuovo EngineState
```

- Nessuna lettura dell'orologio interna: il tempo arriva dallo snapshot (testabilità totale).
- Lo **stato** entra ed esce da `evaluate()`: l'engine resta senza memoria propria; il coordinator lo persiste tra le valutazioni.
- La normalizzazione dei valori grezzi (stringhe "on"/"off", parsing dei float, `timedelta`) diventa un **adapter puro**, anch'esso senza HA: il confine HA/agnostic passa tra "lettura di `hass.states`" e tutto il resto.

### 2. Modello a pilastri

Il comfort si scompone in **pilastri indipendenti**, ciascuno con punteggio 0-100, stato e dettagli:

| Pilastro | Input usati | Base |
| :-- | :-- | :-- |
| **Thermal** (termico) | temperatura, umidità, esterni (stagionalità clo) | **PMV/PPD (ISO 7730 / ASHRAE 55)** con assunzioni dichiarate — approvato, vedi Decisioni Approvate #1 |
| **Humidity** (igrometrico) | umidità relativa, dew point | curve di comfort RH + dew point |
| **Air Quality** (aria) | CO₂ | scala tipo Pettenkofer, curva continua + media pesata nel tempo |
| **Safety** (muffa) | umidità nel tempo | integrale di esposizione (non un pilastro pesato: un **cap di sicurezza**, vedi scelta 3) |

- Ogni sensore a disposizione ha un ruolo esplicito (mappatura completa nella sezione dedicata).
- L'architettura è **estendibile**: futuri pilastri (PM2.5, VOC) si aggiungono senza toccare l'aggregazione.
- Ogni pilastro è **astratto**: il modello interno è sostituibile senza toccare aggregazione né advice.

### 3. Il nuovo score 0-100

- **Aggregazione pesata** dei pilastri disponibili (pesi configurabili; i pilastri mancanti sono esclusi con rinormalizzazione, non penalizzati). — *approvato, Decisioni Approvate #2*
- **Cap di sicurezza**: il rischio muffa (e le condizioni critiche per la salute) **limita il tetto dello score** — un ambiente non sano non può risultare "confortevole". La sicurezza non media: vincola.
- **Level**: lo score mappa su livelli discreti (es. excellent / good / moderate / poor / critical) con isteresi, per dashboard e automazioni.
- **Confidence**: frazione di input disponibili su quelli attesi — l'utente sa quanto può fidarsi del numero.
- **Smoothing**: lo score è stabilizzato nel tempo (reattivo ai peggioramenti, lento nel recupero) — dettagli in iterazione successiva.
- Se i dati core mancano del tutto → score `unknown`, mai un numero inventato.

### 4. Score e advice: due cose diverse

- **Lo score misura l'ambiente** (presence-neutral): "com'è questa stanza adesso". — *approvato, Decisioni Approvate #3*
- **L'advice prescrive azioni** (context-aware): usa finestra, HVAC, presenza, durata apertura → "cosa fare".
- Il layer advice mantiene **il vocabolario e la gerarchia di priorità esistenti** ([decision_model.md](../../docs/decision_model.md)) per non rompere entità e automazioni degli utenti; il `suggested_action` unificato — oggi definito in docs ma mai esposto — viene finalmente cablato ed esposto.

### 5. Retro-compatibilità additiva

- Nessun `unique_id` toccato, nessuna entità rimossa o rinominata, vocabolari degli stati esistenti invariati (`temperature_status`, `humidity_status`, `mold_risk`, alerts, advice, `co2_status`).
- Lo score è un **nuovo sensore additivo** per area, con attributi ricchi (pilastri, confidenza, dettagli).
- Unica divergenza comportamentale intenzionale: la valutazione muffa passa da RH istantanea a **integrale di esposizione** (approvata, Decisioni Approvate #4); tutte le altre divergenze emerse durante l'implementazione verranno segnalate prima di essere introdotte.
- Il modulo `engine.py` viene sostituito da un package `engine/` che re-esporta la superficie pubblica attuale: gli import esistenti (`from .engine import …`) continuano a funzionare senza modifiche (approvato, Decisioni Approvate #6; **AGENTS.md va aggiornato in fase 1**).

---

## ✅ Decisioni Strategiche Approvate (iterazione 2 — 2026-09-24)

### 1. Pilastro termico: PMV/PPD (ISO 7730 / ASHRAE 55)

**Analisi di applicabilità** (la condizione posta: "solo se non richiede sensori che gli utenti non hanno"):

PMV richiede 6 parametri, ma **solo 2 sono sensori fisici — e sono i due che l'integrazione già tratta come core per-area**:

| Parametro | Natura | Nell'integrazione |
| :-- | :-- | :-- |
| **ta** (temperatura aria) | sensore | sensore core per-area, già richiesto dal config flow |
| **RH → pa** (umidità → pressione di vapore) | sensore | sensore core per-area, già richiesto dal config flow |
| **tr** (temp. media radiante) | servirebbe un globotermometro | **assunzione** `tr = ta` (semplificazione standard indoor) |
| **var** (velocità aria) | servirebbe un anemometro | **assunzione** aria ferma (`var = 0`) |
| **clo** (abbigliamento) | fattore umano | **assunzione** stagionale, configurabile (default 0.5 estate / 1.0 inverno) |
| **met** (metabolismo) | fattore umano | **assunzione** 1.0 (sedentario), configurabile |

→ **Zero sensori aggiuntivi per l'utente.** Chi ha T+RH (chiunque abbia un'area funzionante) ottiene il PMV completo.

**Ladder di degradazione** (gestione dei dati mancanti):

| Dati disponibili | Pilastro termico |
| :-- | :-- |
| T + RH | PMV/PPD completo — score termico = 100 − PPD (normalizzato) |
| solo T | fallback: curva a banda ancorata alla banda comfort configurata, confidenza ridotta |
| solo RH | pilastro termico non disponibile ( resta quello igrometrico) |
| né T né RH | score `unknown` (vedi "Aggregazione": servono pilastri core) |

**Limitazioni dichiarate** (verranno documentate anche nella docs finale):
- `tr = ta` non cattura l'asimmetria radiante (es. vetrate grandi fredde): comfort sovrastimato vicino a esse.
- clo/met sono medie di popolazione: la percezione individuale varia.
- Validità nominale |PMV| ≤ 2 (clamp a ±3 per lo scoring).
- Futuro possibile: modello adattivo EN 16798-1 (richiede la running-mean della temperatura esterna — dato già disponibile).

### 2. Aggregazione: media pesata + cap di sicurezza

I pilastri pesano sullo score; la sicurezza (muffa) non pesa: **limita il tetto**. Un ambiente con muffa non può mai risultare confortevole, per quanto buone siano temperatura e CO₂.

### 3. Score ambiente puro

Lo score misura l'ambiente indipendentemente dalla presenza. La presenza **modula solo l'urgenza degli advice** (meccanismo esatto = decisione tattica aperta).

### 4. Muffa: integrale di esposizione — cambiamento comportamentale approvato

La valutazione passa da RH istantanea (con isteresi a stringa, falsi allarmi su picchi passeggeri: doccia, cottura) a **integrale di esposizione con decadimento** — memoria reale dell'umidità accumulata nel tempo. Approvato esplicitamente dall'utente: le entità espongono lo stesso vocabolario (`low/medium/high`) ma i valori cambieranno (meno falsi positivi, allarme più lento, sgancio graduale).

### 5. Score a livello casa: differito

Rimandato a un task futuro separato (con la nota che il design a contratti lo rende bancale: pesare le `AreaEvaluation`, es. per presenza).

### 6. `engine.py` → package `engine/`

Approvata la sostituzione con re-export della superficie pubblica. Lo spostamento avviene con `mv` (**non** `git mv`, che implicherebbe staging vietato ex AGENTS.md): la detection del rename è a commit-time per similarità di contenuto, la storia è comunque preservata. **AGENTS.md va aggiornato contestualmente** (sezione Architecture: `engine.py` → `engine/` con i suoi moduli) — attività assegnata alla Fase 1.

---

## 🗺️ Mappa Sensore → Ruolo

Ogni sensore a disposizione ha un ruolo esplicito nell'engine:

| Sensore | Ruolo nell'engine |
| :-- | :-- |
| **Temperatura area** | Pilastro termico (PMV); pilastro igrometrico (dew point, margine condensazione); `temperature_status`; `temperature_delta` vs esterno |
| **Umidità area** | Pilastro termico (pa per il PMV); pilastro igrometrico (curva RH); integrale di esposizione muffa; dew point; logica ventilazione; `humidity_status` |
| **CO₂ area** | Pilastro qualità dell'aria (curva continua + media pesata nel tempo); trigger advice ventilazione; `co2_status`; urgenza advice ↑ se presenza (tattica) |
| **Finestra area** | Solo advice: `open_window` / `close_window` (dopo `max_open_duration`); l'effetto ambientale di una finestra aperta è già misurato da T/RH/CO₂ → lo score non la penalizza direttamente |
| **Riscaldamento area** | Solo advice: `heat` soppresso se heating già ON (semantica esistente da preservare) |
| **Raffrescamento area** | Solo advice: `cool` soppresso se cooling già ON (semantica esistente da preservare) |
| **Deumidificazione area** | Solo advice: `dehumidify` soppresso se deumidificatore già ON (semantica esistente da preservare) |
| **Presenza area** | NON entra nello score (scelta approvata #3); modula l'urgenza degli advice (meccanismo = decisione tattica) |
| **Temperatura esterna** | Logica ventilazione (delta umidità assoluta); stagionalità clo (se auto, tattica); `temperature_delta`; flag termico per advice finestra (tattica) |
| **Umidità esterna** | Logica ventilazione (delta umidità assoluta) |

Principio guida: **i sensori di contesto (finestra, HVAC, presenza) alimentano l'advice; i sensori ambientali (T, RH, CO₂, esterni) alimentano lo score**.

---

## 📋 Analisi dello Stato Attuale (sintesi)

Punti di partenza e criticità che motivano il redesign (analisi dettagliata in iterazione successiva):

1. **Nessuno score**: l'utente ha stati discreti (cold/hot, dry/humid…) ma nessuna misura continua del comfort.
2. **Motore frammentato**: `engine.py` è puro ma è una raccolta di funzioni con firme posizionali lunghissime e default duplicati rispetto a `DEFAULT_THRESHOLDS`; il coordinator di fatto esegue metà della valutazione (parsing, merge soglie, orchestrazione) → logica non riutilizzabile e nel posto sbagliato.
3. **Confort termico povero**: banda fissa 18-26 °C che ignora umidità, stagionalità, abbigliamento.
4. **Muffa a istantanea**: RH istantanea con isteresi a stringa — falsi allarmi da picchi passeggeri e nessuna memoria reale dell'esposizione.
5. **CO₂ a soglia singola**: niente curva continua né media pesata nel tempo.
6. **`evaluate_suggested_action` mai cablato**: descritto nella documentazione, presente nel codice, usato solo dai test.
7. **Nessuna gestione dell'incertezza**: manca la distinzione tra "non configurato" e "non disponibile", manca una confidenza del risultato.

Punti di forza da **conservare**: psocrometrie pure e corrette, logica di ventilazione basata sul delta di umidità assoluta (buona scienza), separazione engine/psychrometrics già dichiarata in AGENTS.md, suite di test solida.

---

## 🏗️ Architettura Target (schizzo)

```text
custom_components/comfort/
    engine/                      ← il motore agnostico (sostituisce engine.py)
        __init__.py              → API pubblica: evaluate() + re-export superficie attuale
        types.py                 → contratti: AreaSnapshot, EngineConfig, EngineState, AreaEvaluation
        adapter.py               → normalizzazione pura: valori grezzi → snapshot; options/soglie → EngineConfig
        thermal.py               → pilastro termico (PMV/PPD + fallback a banda)
        humidity.py              → pilastro igrometrico + esposizione muffa + condensazione
        air_quality.py           → pilastro CO₂
        aggregation.py           → score, pesi, cap, confidenza, livelli, smoothing
        advice.py                → advice + suggested_action (gerarchia esistente)
    psychrometrics.py            ← resta dov'è (puro, riutilizzato dall'engine)
    coordinator.py               ← si riduce a: leggere HA → adapter → evaluate → distribuire
    entities/area/score.py       ← nuovo sensore score (fase finale)
```

```text
Flusso:  hass.states ─► adapter ─► snapshot ─► engine.evaluate() ─► evaluation ─► AreaComfortData ─► entità
         config entry ─► build_config (merge puro) ─► EngineConfig ─┘
         AreaComfortData.engine_state ─────────────────────────► EngineState (persistito dal coordinator)
```

---

## 📐 Contratti Dati (`engine/types.py`)

Il cuore del disaccoppiamento. Tutte le dataclass sono `frozen`. Le enum esistenti (`Level`, `MoldRisk`, `Ventilation`, `WindowState`, `HeatingState`, `CoolingState`, `DehumidificationState`, `WindowAdvice`, `HeatingAdvice`, `CoolingAdvice`, `DehumidificationAdvice`, `VentilationAdvice`) e le dataclass `AreaAlerts`/`AreaAdvice` **migrano identiche** in `types.py`; il re-export in `engine/__init__.py` preserva la superficie pubblica (nessun import esistente si rompe). Unica enum nuova: `ScoreLevel`.

### Ingressi

```python
class ScoreLevel(StrEnum):
    """Livello di comfort derivato dallo score."""
    EXCELLENT = "excellent"    # ≥ 85
    GOOD = "good"              # 70–84
    MODERATE = "moderate"      # 50–69
    POOR = "poor"              # 35–49
    CRITICAL = "critical"      # < 35
    UNKNOWN = "unknown"        # score non calcolabile


@dataclass(frozen=True)
class OutdoorConditions:
    temperature: float | None = None   # °C
    humidity: float | None = None       # % RH


@dataclass(frozen=True)
class AreaSnapshot:
    """Valori misurati di un'area a un istante: l'unico ingresso ambientale dell'engine."""
    measured_at: datetime                                          # UTC, fornito dal chiamante
    temperature: float | None = None                               # °C
    humidity: float | None = None                                   # % RH
    co2_ppm: float | None = None                                    # ppm
    window_state: WindowState = WindowState.UNKNOWN
    window_open_for: timedelta | None = None                        # None se chiusa/sconosciuta
    heating: HeatingState = HeatingState.UNKNOWN
    cooling: CoolingState = CoolingState.UNKNOWN
    dehumidification: DehumidificationState = DehumidificationState.UNKNOWN
    presence: bool | None = None                                    # None = non configurata/non disponibile
    outdoor: OutdoorConditions = OutdoorConditions()


@dataclass(frozen=True)
class Weights:
    """Pesi dell'aggregazione — rinormalizzati sui pilastri disponibili."""
    thermal: float = 0.40
    humidity: float = 0.30
    air: float = 0.30


@dataclass(frozen=True)
class ExpectedInputs:
    """Quali input l'area è configurata per fornire — base della confidenza."""
    temperature: bool = False
    humidity: bool = False
    co2: bool = False
    outdoor: bool = False


@dataclass(frozen=True)
class EngineConfig:
    """Parametri per-area già risolti dal config builder (puro):
    DEFAULT_THRESHOLDS ← options ← override per-area ← default del motore per i parametri nuovi.
    Nessuna chiave options esistente cambia nome o forma."""
    # ── Termico (PMV/PPD; fallback a banda se manca RH) ──
    met: float = 1.0
    clo: float = 0.75                    # risolto dal builder: fisso o stagionale (tattica #6)
    min_comfortable_temp: float = 18.0   # chiave options esistente
    max_comfortable_temp: float = 26.0   # chiave options esistente
    band_margin: float = 6.0             # punto-0 della curva di fallback oltre la banda
    min_critical_temp: float = 16.0      # chiave options esistente; suggested_action (precisazione BOZZA 5)
    max_critical_temp: float = 28.0      # chiave options esistente; suggested_action (precisazione BOZZA 5)
    # ── Igrometrico ──
    min_comfortable_hum: float = 40.0    # chiave options esistente
    max_comfortable_hum: float = 60.0     # chiave options esistente
    rh_floor: float = 20.0                # RH sotto cui score 0
    rh_ceiling: float = 85.0              # RH sopra cui score 0
    dp_floor: float = 5.0                # dew point sotto cui 0
    dp_optimal_min: float = 10.0         # plateau dew point
    dp_optimal_max: float = 16.0
    dp_ceiling: float = 24.0             # dew point sopra cui 0
    rh_dp_blend: float = 0.6              # peso della curva RH (1−blend alla curva DP)
    condensation_warning: float = 3.0     # margine (ta − dew_point) sotto cui warning
    # ── Qualità dell'aria ──
    co2_optimal: float = 800.0            # ≤ → 100
    co2_acceptable: float = 1000.0       # → 90
    co2_high: float = 1500.0              # → 60
    co2_poor: float = 2000.0              # → 30
    co2_floor: float = 5000.0             # → 0
    co2_ema_tau: timedelta = timedelta(minutes=45)
    co2_advice_threshold: float = 1000.0  # semantica advice esistente
    # ── Ventilazione e finestra (semantica esistente da preservare) ──
    vent_tolerance: float = 1.5
    vent_min_hum: float = 60.0
    max_open_duration: timedelta = timedelta(minutes=30)
    # ── Muffa: integrale di esposizione ──
    mold_medium: float = 70.0             # chiave options esistente (soglia RH di accumulo)
    mold_high: float = 75.0               # chiave options esistente (fast path)
    exposure_half_life: timedelta = timedelta(hours=24)
    exposure_medium: float = 20.0         # %·h per rischio medium
    exposure_high: float = 60.0           # %·h per rischio high
    exposure_hysteresis: float = 5.0      # %·h di margine di sgancio
    # ── Aggregazione ──
    weights: Weights = Weights()
    mold_cap_medium: float = 69.0         # rischio medium → score ≤ 69
    mold_cap_high: float = 34.0           # rischio high  → score ≤ 34
    # ── Livelli (costanti del motore, NON opzioni) ──
    level_hysteresis: float = 3.0
    # ── Smoothing ──
    smoothing_tau_down: timedelta = timedelta(minutes=5)   # peggioramenti: reazione rapida
    smoothing_tau_up: timedelta = timedelta(minutes=20)     # miglioramenti: recupero graduale
    # ── Confidenza ──
    expected: ExpectedInputs = ExpectedInputs()


@dataclass(frozen=True)
class EngineState:
    """Memoria tra le valutazioni: entra ed esce da evaluate(); la persiste il coordinator."""
    mold_exposure: float = 0.0           # %·h accumulati (con decadimento)
    mold_risk: MoldRisk | None = None    # ultimo rischio, per l'isteresi (precisazione BOZZA 4)
    co2_ema: float | None = None          # ppm
    smoothed_score: float | None = None
    level: ScoreLevel | None = None       # ultimo livello, per l'isteresi
    last_evaluated_at: datetime | None = None
```

### Uscite

```python
@dataclass(frozen=True)
class PillarResult:
    score: float | None         # 0–100; None = non disponibile
    available: bool
    status: str                 # vocabolari esistenti dove applicabile
    details: dict[str, Any]     # dettagli del pilastro (vedi tabella sotto)


@dataclass(frozen=True)
class SafetyResult:
    mold_risk: MoldRisk                 # vocabolario esposto: low/medium/high (precisazione BOZZA 5)
    mold_exposure: float                # %·h
    condensation_margin: float | None   # ta − dew_point; None senza T+RH
    applied_cap: float | None           # tetto applicato (69/34); None se nessun cap


@dataclass(frozen=True)
class AreaEvaluation:
    score: int | None            # 0–100 con smoothing; None = unknown
    score_raw: int | None         # pre-smoothing, per automazioni reattive
    level: ScoreLevel
    confidence: float              # 0–1
    thermal: PillarResult          # details: pmv, ppd, model ("pmv" | "band")
    humidity: PillarResult         # details: dew_point, rh_score, dp_score
    air_quality: PillarResult      # details: co2_instant, co2_ema
    safety: SafetyResult
    alerts: AreaAlerts             # contratto esistente, invariato
    advice: AreaAdvice              # contratto esistente, invariato
    suggested_action: str          # cablato, modello decisionale: none/monitor/ventilate/heating/cooling/dehumidify_or_heat + unknown (precisazione BOZZA 5)
    issues: list[str]              # machine-readable, es. ["thermal_cold", "co2_high", "mold_exposure_medium"]
    # Metriche derivate — vocabolari e semantica identici agli odierni AreaComfortData:
    temperature_status: str        # cold/comfortable/hot/unknown
    humidity_status: str           # dry/comfortable/humid/unknown
    co2_status: str                # optimal/acceptable/high/critical/not_configured/unknown
    ventilation_advice: str        # ventilate/avoid/neutral/unknown
    absolute_humidity: float | None
    dew_point: float | None
    temperature_delta: float | None        # temp − esterna, arrotondato a 2
    humidity_absolute_delta: float | None  # ass_int − ass_est, arrotondato a 2
    state: EngineState             # nuovo stato da persistere per la prossima valutazione
```

### API pubblica

```python
def evaluate(
    snapshot: AreaSnapshot,
    config: EngineConfig,
    state: EngineState | None = None,
) -> AreaEvaluation:
    """Unico punto d'ingresso dell'engine: pura, deterministica, senza I/O né import HA."""
```

Regole del contratto:

- `state=None` → prima valutazione: esposizione 0, EMA = istantaneo, smoothed = raw.
- `EngineConfig` elenca **tutto** ciò che l'engine può leggere; quale parte sia esposta in UI (options / number entity) è la tattica #1, differita. Il config builder (puro) riempie i parametri non esposti con i default del motore.
- Disponibilità dei pilastri: termico come da ladder (BOZZA 2); igrometrico — **T+RH** → blend RH+DP, **solo RH** → sola curva RH, **solo T** → non disponibile; aria — solo CO₂ configurata e disponibile.
- Score computabile se **almeno un pilastro tra termico e igrometrico** è disponibile; altrimenti `unknown` (una stanza senza T né RH non ha un comfort misurabile).

---

## 📊 Valori di Default e Razionale

I default sono dichiarati inline nei contratti; qui se ne spiega la scelta — questa sezione sarà la base dei test (Fase 5).

### Termico

| Valore | Razionale |
| :-- | :-- |
| `score = (100 − PPD) / 0.95`, clamp [0,100] | PPD ha minimo 5 a PMV=0 (non tutti saranno mai pienamente soddisfatti); la divisione per 0.95 riporta il migliore (PPD 5) a 100 e il peggiore a 0 |
| clamp \|PMV\| ≤ 3 | dominio di validità della formula PPD |
| fallback a banda: 100 su [18,26], 0 a 12/32 | banda = soglie comfort esistenti (riuso chiavi options); degradazione lineare con margine 6 °C |

### Igrometrico

| Valore | Razionale |
| :-- | :-- |
| RH plateau [40,60] | banda comfort esistente (chiavi options), zero nuovi concetti per chi già configura le soglie |
| RH 0 a 20 / a 85 | 20 = secchezza estrema (respiro, pelle, staticità); 85 = saturazione percepita |
| DP plateau [10,16] | letteratura (Lstiburek): intervallo percepito "ideale" |
| DP 0 a 5 / a 24 | 5 = aria molto secca; 24 = tropicale opprimente |
| blend 0.6 RH + 0.4 DP | l'RH è la metrica familiare all'utente; il DP cattura la sensazione "umido" termicamente più corretta |
| condensation warning < 3 °C | margine tipico rispetto ai ponti termici delle pareti perimetrali |

### Qualità dell'aria

| Valore | Razionale |
| :-- | :-- |
| ≤800 → 100 | Pettenkofer ottimale |
| 1000 → 90; 1500 → 60; 2000 → 30; 5000 → 0 | 1000 = soglia storica di malessere lieve; 1500 = sonnolenza/lamentele diffuse; 2000 = aria scarsa; 5000 = limite occupazionale 8h |
| EMA τ 45 min | costante di tempo tipica di riempimento/svuotamento di una stanza reale |
| pillar = min(score istantaneo, score EMA) | peggiora subito allo spike di CO₂; recupera solo quando l'accumulo reale è sceso — stessa filosofia dello smoothing del punteggio |

### Muffa (integrale di esposizione)

| Valore | Razionale |
| :-- | :-- |
| `E(t) = E·e^(−ln2·Δt/24h) + max(0, RH − mold_medium)·Δt` | la muffa cresce su tempi di giorni: memoria lunga con decadimento esponenziale |
| medium a 20 %·h; high a 60 %·h | 20 ≈ una serata a RH 75% (5 sopra soglia × 4h); 60 ≈ RH 80% sostenuta per 6h |
| isteresi 5 %·h sullo sgancio | evita oscillazioni intorno alle soglie |
| fast path: RH > mold_high → almeno medium subito | non aspetta l'accumulo quando l'umidità è già critica adesso |
| RH assente → solo decadimento, nessun accumulo | un sensore che salta una lettura non deve né congelare né far crescere l'esposizione |
| cap 69 / 34 | medium non può mai apparire "good" (≥70); high è garantito "critical" (<35): coerenza visiva con le bande |

### Aggregazione, livelli, smoothing, confidenza

| Valore | Razionale |
| :-- | :-- |
| pesi 0.40 / 0.30 / 0.30 | il termico domina la percezione del comfort; senza CO₂ → rinormalizzazione 0.57/0.43 |
| livelli 85 / 70 / 50 / 35, isteresi 3 punti | cinque livelli percepibili; l'isteresi evita il flapping intorno alle soglie |
| smoothing: τ 5 min in peggioramento, 20 min in miglioramento | i problemi diventano visibili subito; i recuperi non creano altalene su letture rumorose |
| confidenza: pesi 0.35 T / 0.35 RH / 0.20 CO₂ / 0.10 outdoor, pesati solo sugli attesi | T+RH sono il core; CO₂ e esterni pesano proporzionalmente al loro contributo |

---

## 🛠️ Fasi di Lavoro (Fasi 1-9 specificate)

> Ogni fase: una sessione, test, spunta di avanzamento, commit Conventional suggerito
> (**senza mai eseguire `git commit` né `git add`**, come da AGENTS.md).
> Tutte le fasi sono specificate; l'esecuzione avviene una fase per sessione, dopo la conferma della specifica.

### Fase 1 — Package `engine/`, contratti dati e adapter puro

> **Commit suggerito**: `refactor(engine): replace engine module with agnostic engine package (contracts + adapter)`

**Obiettivo**: sostituire il modulo `engine.py` con il package `engine/` preservando ogni import esistente; creare i contratti dati e l'adapter puro approvati (BOZZA 3).

**File coinvolti**: `custom_components/comfort/engine.py` (→ `engine/legacy.py`), `engine/__init__.py`, `engine/types.py`, `engine/adapter.py` (nuovi), [AGENTS.md](../../AGENTS.md), `tests/test_engine_types.py`, `tests/test_engine_adapter.py`, `tests/test_engine_purity.py` (nuovi).

**Attività**:

1. **Sostituzione modulo → package**:
   - `mv custom_components/comfort/engine.py custom_components/comfort/engine/legacy.py` — con `mv` e **non** `git mv` (lo staging è vietato ex AGENTS.md; la detection del rename avviene a commit-time per similarità di contenuto, la storia resta preservata).
   - In `legacy.py` adeguare l'import relativo: `from .psychrometrics import …` → `from ..psychrometrics import …`. Nessun'altra modifica.
2. **Spostamento dei tipi condivisi in `types.py`**: spostare **identici** (nomi, valori, campi, property) le 12 enum esistenti + `AreaAdvice` + `AreaAlerts`; `legacy.py` li importa da `.types`. Il resto di `legacy.py` non cambia.
3. **`engine/__init__.py`**: re-export **esplicito** di tutta la superficie pubblica attuale (le 12 enum, `AreaAdvice`, `AreaAlerts`, le 8 funzioni `evaluate_*`) più i nuovi nomi dei contratti (`AreaSnapshot`, `OutdoorConditions`, `EngineConfig`, `EngineState`, `AreaEvaluation`, `PillarResult`, `SafetyResult`, `ScoreLevel`, `Weights`, `ExpectedInputs`). `evaluate()` non esiste ancora: arriva in Fase 7.
4. **`engine/types.py`**: i contratti della sezione "Contratti Dati", incluse le precisazioni della BOZZA 4 (campo `EngineState.mold_risk`).
5. **`engine/adapter.py`** (puro):
   - `parse_float(value) -> float | None` — None, "unknown", "unavailable", stringhe non numeriche → None.
   - `parse_bool(value) -> bool | None` — "on"/"true"/"1" → True; "off"/"false"/"0" → False; resto → None.
   - `parse_window_state(value) -> WindowState` — "on"/"open"/"true"/"1" → OPEN; "off"/"closed"/"false"/"0" → CLOSED; resto → UNKNOWN.
   - `elapsed_since(moment, now) -> timedelta | None`.
   - `build_snapshot(measured_at, temperature_raw, humidity_raw, co2_raw, window_raw, window_last_changed, heating_raw, cooling_raw, dehumidification_raw, presence_raw, outdoor) -> AreaSnapshot` — dai valori grezzi allo snapshot: HVAC = `*.UNKNOWN` se `parse_bool` ritorna None, altrimenti ON/OFF; finestra: stato + durata di apertura solo se OPEN.
   - `build_config(raw_thresholds, raw_overrides, area_id, expected) -> EngineConfig` — merge puro secondo la mappatura sotto; tutto ciò che non è nelle options resta al default del motore (`clo` fisso 0.75 in questa fase; stagionalità = tattica #6).
6. **AGENTS.md** — sezione Architecture: sostituire la riga di `engine.py` con la descrizione del package (`engine/`: motore agnostico puro — contratti, adapter, pilastri, aggregazione, advice; nessun import Home Assistant, enforcement via test) ed elencarne i moduli.
7. **Test**:
   - `test_engine_types.py`: default di `EngineConfig` pinnati sulle tabelle "Valori di Default"; immutabilità (frozen); default di `AreaSnapshot`/`EngineState`; valori `ScoreLevel`; `Weights` somma 1.
   - `test_engine_adapter.py`: parsing (inclusi i casi "unknown"/"unavailable"/garbage); `build_snapshot` end-to-end; precedenza `build_config` (default < options < override per-area); conversione `max_open_duration` (secondi) → `timedelta`.
   - `test_engine_purity.py`: analisi AST di ogni `.py` in `engine/` e di `psychrometrics.py`: nessun import che risolva in `homeassistant`.
8. **Prova di equivalenza**: `tests/test_engine.py` e i test di coordinator/entities passano **senza modifiche** (nessun import da toccare fuori dal package).

**Mappatura options → EngineConfig** (solo chiavi esistenti; nessuna nuova chiave richiesta all'utente):

| Chiave (options / override per-area) | Campo `EngineConfig` |
| :-- | :-- |
| `thresholds.temperature.min_comfortable` | `min_comfortable_temp` |
| `thresholds.temperature.max_comfortable` | `max_comfortable_temp` |
| `thresholds.temperature.min_critical` | `min_critical_temp` |
| `thresholds.temperature.max_critical` | `max_critical_temp` |
| `thresholds.humidity.min_comfortable` | `min_comfortable_hum` |
| `thresholds.humidity.max_comfortable` | `max_comfortable_hum` |
| `thresholds.humidity.mold_medium` | `mold_medium` |
| `thresholds.humidity.mold_high` | `mold_high` |
| `thresholds.ventilation.tolerance` | `vent_tolerance` |
| `thresholds.ventilation.min_humidity` | `vent_min_hum` |
| `thresholds.window.max_open_duration` (secondi) | `max_open_duration` |
| `overrides[area_id][temperature\|humidity][…]` | vince sulla chiave globale corrispondente |

**Criteri di accettazione**:
- [ ] Nessun chiamante (coordinator, entities, number, diagnostics, test esistenti) modifica i propri import.
- [ ] `tests/test_engine.py` passa invariato.
- [ ] Test di purezza attivo su `engine/` e `psychrometrics.py`.
- [ ] Default di `EngineConfig` pinnati alle tabelle di questo prompt.
- [ ] `build_config` rispetta la precedenza e non introduce nuove chiavi options.
- [ ] AGENTS.md aggiornato (Architecture).
- [ ] `make test` e `make lint` passano.

### Fase 2 — Pilastro termico (PMV/PPD)

> **Commit suggerito**: `feat(engine): add thermal pillar with ISO 7730 PMV/PPD`

**Obiettivo**: il pilastro termico secondo le specifiche approvate: PMV/PPD con T+RH, fallback a banda con solo T, `temperature_status` invariato.

**File coinvolti**: `psychrometrics.py`, `engine/thermal.py` (nuovo), `tests/test_psychrometrics.py`, `tests/test_engine_thermal.py` (nuovo).

**Attività**:

1. **`psychrometrics.calculate_vapor_pressure(temp, humidity) -> float`** (Pa) — Magnus coerente con `calculate_dew_point` (17.27 / 237.7): `es(ta) = 6.112·exp(17.27·ta/(237.7+ta))` in hPa; `pa = RH/100 · es(ta) · 100`.
2. **`engine/thermal.py`**:
   - `calculate_pmv(ta, rh, met, clo, var=0.0, tr=None) -> float` — modello Fanger (ISO 7730), con `tr = ta` se assente e lavoro esterno `W = 0`:
     - `M = met·58.15`; `Icl = clo·0.155` (1 clo = 0.155 m²·K/W); `fcl = 1.0 + 1.29·Icl` se `Icl ≤ 0.078`, altrimenti `1.05 + 0.645·Icl`; `hc = max(2.38·|tcl−ta|^0.25, 12.1·√var)`.
     - `tcl` risolta per punto fisso (init `tcl = ta`, tolleranza 1e-3 °C, max 50 iterazioni).
     - Carico termico `L` a sei termini; `PMV = (0.303·e^(−0.036·M) + 0.028)·L`.
     - ⚠️ **I coefficienti esatti vanno verificati contro ISO 7730:2005 / ASHRAE 55** durante l'implementazione (il prompt dà la struttura; i test di riferimento sono l'ancora di validazione).
   - `calculate_ppd(pmv) -> float` — `100 − 95·exp(−0.03353·PMV⁴ − 0.2179·PMV²)`, con `|PMV|` clampato a 3.
   - `evaluate_thermal(temperature, humidity, config) -> PillarResult`:
     - **T+RH** → `score = clamp((100 − PPD)/0.95, 0, 100)`; `details = {"pmv", "ppd", "model": "pmv"}`.
     - **solo T** → curva a banda: 100 su [`min_comfortable_temp`, `max_comfortable_temp`], 0 a `min − band_margin` / `max + band_margin`, lineare fuori; `details = {"model": "band"}`.
     - **altrimenti** → `available = False`, `score = None`.
     - `status` = `temperature_status` con semantica invariata (cold/comfortable/hot/unknown sulle soglie comfort).
3. **Test** (`test_engine_thermal.py` + estensioni a `test_psychrometrics.py`):
   - Pressione di vapore coerente con il dew point (a RH 50 ≈ metà della saturazione).
   - **PMV/PPD ancorati a punti di riferimento pubblicati** (tabelle ISO 7730 / ASHRAE 55, es. Thermal Comfort Tool); sanity: 22 °C/50%/clo 1.0 → PMV ≈ −0.1÷−0.4; 26 °C/50%/clo 0.5 → ≈ 0; 17 °C/50%/clo 1.0 → < −1; 30 °C/60%/clo 0.5 → > +1.
   - PPD: PMV 0 → 5; |PMV| 3 → ≈ 99.
   - Monotonia: a clo 0.5, score(24 °C) ≥ score(28 °C) ≥ score(32 °C); score sempre in [0,100].
   - Fallback a banda: 100 a 18 e 26; 0 a ≤12 e ≥32; 15 → 50; 29 → 50.
   - `temperature_status`: cold/comfortable/hot/unknown invariato.
4. **Nota**: `legacy.evaluate_temperature_status` resta temporaneamente duplicato (rimozione in Fase 9).

**Criteri di accettazione**:
- [ ] PMV/PPD validati contro punti di riferimento pubblicati e pinnati nei test.
- [ ] Ladder di degradazione completo e testato (T+RH / solo T / solo RH / nessuno).
- [ ] `temperature_status` con semantica identica all'attuale.
- [ ] `make test` e `make lint` passano.

### Fase 3 — Pilastro umidità + integrale muffa + condensazione

> **Commit suggerito**: `feat(engine): add humidity pillar with mold exposure integral and condensation margin`

**Obiettivo**: pilastro igrometrico (RH + dew point), integrale di esposizione muffa con isteresi (cambiamento comportamentale approvato — Decisione #4), margine di condensazione.

**File coinvolti**: `engine/humidity.py` (nuovo), `tests/test_engine_humidity.py` (nuovo).

**Attività**:

1. **`engine/humidity.py`**:
   - `evaluate_rh_score(humidity, config) -> float` — 0 a ≤ `rh_floor`; 100 su [`min_comfortable_hum`, `max_comfortable_hum`]; 0 a ≥ `rh_ceiling`; lineare negli intervalli esterni.
   - `evaluate_dp_score(dew_point, config) -> float` — 0 a ≤ `dp_floor`; 100 su [`dp_optimal_min`, `dp_optimal_max`]; 0 a ≥ `dp_ceiling`; lineare fuori.
   - `evaluate_humidity(temperature, humidity, config) -> PillarResult`:
     - **T+RH** → `score = rh_dp_blend·rh_score + (1 − rh_dp_blend)·dp_score`; `details = {"rh_score", "dp_score", "dew_point"}`.
     - **solo RH** → sola curva RH (annotato nei details).
     - **solo T / nessuno** → `available = False`.
     - `status` = `humidity_status` con semantica invariata (dry/comfortable/humid/unknown).
   - `update_mold_exposure(prior, humidity, dt, config) -> float` — `E = prior·exp(−ln2·dt/exposure_half_life) + max(0, RH − mold_medium)·dt_h`; RH assente → solo decadimento; `dt` None o prima valutazione → 0.
   - `evaluate_safety(temperature, humidity, state, dt, config) -> SafetyResult`:
     - Aggiorna l'esposizione; `mold_risk` con **isteresi** (da `state.mold_risk`): MEDIUM se E ≥ `exposure_medium` **o fast path** RH > `mold_high`; HIGH se E ≥ `exposure_high`; discesa solo sotto soglia − `exposure_hysteresis` (MEDIUM→low sotto 15 %·h, HIGH→MEDIUM sotto 55 %·h).
     - `condensation_margin = ta − dew_point` (solo con T+RH); warning se < `condensation_warning`.
     - `applied_cap`: HIGH → 34, MEDIUM → 69, altrimenti None.
     - `mold_exposure` nel result = **nuova** esposizione (da persistere nello stato).
2. **Nota di comportamento (approvata — Decisione #4)**: con sensore RH assente il rischio resta quello dell'esposizione ricordata in decadimento (non torna subito a "ok"): da documentare in Fase 8.
3. **Test** (`test_engine_humidity.py`):
   - Curve: RH 30 → 50, 70 → 60, 75 → 40; DP 20 → 50; plateau esatti.
   - Blend: 22 °C/50% → 100 (RH e DP entrambi in plateau).
   - Esposizione: step orari a RH 80% → MEDIUM entro ~3h; RH 76% → fast path immediato; isteresi di sgancio; decadimento: E=40, 24h senza letture → ~20.
   - Condensazione: margine con i dew point esatti di `psychrometrics`; warning sotto 3 °C.
   - Cap: MEDIUM → 69; HIGH → 34; low → None.
   - Prima valutazione (`state` None): E=0, rischio low (o fast path).
   - `humidity_status` invariato.

**Criteri di accettazione**:
- [ ] Curve e blend conformi alle tabelle di default, pinnati nei test.
- [ ] Integrale con decadimento, fast path e isteresi testati su sequenze temporali.
- [ ] `humidity_status` con semantica identica all'attuale.
- [ ] `make test` e `make lint` passano.

### Fase 4 — Pilastro qualità dell'aria (CO₂)

> **Commit suggerito**: `feat(engine): add air quality pillar with continuous CO2 curve and EMA`

**Obiettivo**: pilastro della qualità dell'aria basato su CO₂: curva continua (tipo scala Pettenkofer), media pesata esponenziale nel tempo (EMA) con costante configurabile, combinazione istantanea/accumulo, `co2_status` invariato.

**File coinvolti**: `engine/air_quality.py` (nuovo), `tests/test_engine_air_quality.py` (nuovo).

**Attività**:

1. **`engine/air_quality.py`**:
   - `evaluate_co2_curve(ppm: float, config: EngineConfig) -> float` — curva continua a tratti basata sui punti approvati:
     - `ppm ≤ co2_optimal` (800) → 100.
     - `co2_optimal < ppm ≤ co2_acceptable` (800–1000) → interpolazione lineare da 100 a 90.
     - `co2_acceptable < ppm ≤ co2_high` (1000–1500) → interpolazione lineare da 90 a 60.
     - `co2_high < ppm ≤ co2_poor` (1500–2000) → interpolazione lineare da 60 a 30.
     - `co2_poor < ppm ≤ co2_floor` (2000–5000) → interpolazione lineare da 30 a 0.
     - `ppm > co2_floor` (5000) → 0.
   - `update_co2_ema(prior_ema: float | None, ppm: float | None, dt: timedelta | None, tau: timedelta) -> float | None`:
     - se `ppm` è None: ritorna `prior_ema` invariato (nessuna lettura: la memoria resta ferma — precisazione BOZZA 5).
     - se `prior_ema` è None o `dt` è None o `dt.total_seconds() <= 0`: ritorna `ppm` (inizializzazione).
     - altrimenti: `α = 1 − exp(−Δt / τ)`; `nuovo_ema = prior_ema + α·(ppm − prior_ema)`.
   - `evaluate_air_quality(co2_ppm: float | None, prior_ema: float | None, dt: timedelta | None, config: EngineConfig) -> tuple[PillarResult, float | None]`:
     - se `co2_ppm is None`:
       - `PillarResult(score=None, available=False, status="unknown", details={"co2_instant": None, "co2_ema": prior_ema})`, nuovo EMA = `prior_ema`.
     - se `co2_ppm` presente:
       - aggiorna l'EMA tramite `update_co2_ema`.
       - calcola `score_instant = evaluate_co2_curve(co2_ppm, config)`.
       - calcola `score_ema = evaluate_co2_curve(nuovo_ema, config)`.
       - `score = min(score_instant, score_ema)` — filosoficamente reattivo ai picchi e prudente nel recupero (razionale approvato BOZZA 3).
       - `status = evaluate_co2_status(co2_ppm)` (ottimale/acceptable/high/critical invariato).
       - `details = {"co2_instant": co2_ppm, "co2_ema": nuovo_ema, "score_instant": score_instant, "score_ema": score_ema}`.
       - Ritorna `(PillarResult, nuovo_ema)`.
2. **Test** (`test_engine_air_quality.py`):
   - Curva continua: 400 → 100; 800 → 100; 900 → 95; 1000 → 90; 1250 → 75; 1500 → 60; 1750 → 45; 2000 → 30; 3500 → 15; 5000 → 0; 6000 → 0.
   - Monotonia decrescente su tutto il dominio [0, 10000].
   - EMA su sequenze temporali:
     - step istantaneo 400 → 1600 ppm: al tempo zero EMA=400, dopo Δt = τ (45 min) EMA ≈ 400 + 0.632·1200 = 1158.4 ppm; dopo 3τ (135 min) EMA ≈ 1540 ppm.
     - spike breve: 400 ppm per ore → spike a 2000 per 2 minuti → score istantaneo crolla a 30, score finale = 30 (min); appena torna a 400, score istantaneo sale a 100 ma EMA resta elevato (~470) → recupero graduale.
     - `dt` None o prima valutazione: EMA = valore letto.
     - `co2_ppm` None: l'EMA non cambia (`prior_ema`).
   - `co2_status` semantica identica all'attuale (`optimal`/`acceptable`/`high`/`critical`).
   - Pilastro non disponibile se `co2_ppm is None`.

**Criteri di accettazione**:
- [ ] Curva CO₂ continua con punti di controllo esatti ancorati alle specifiche.
- [ ] EMA matematicamente corretta, con reattività al peggioramento istantaneo via `min(instant, ema)`.
- [ ] `co2_status` preserva il vocabolario e le soglie esistenti.
- [ ] `make test` e `make lint` passano.

### Fase 5 — Aggregazione, pesi, cap di sicurezza, livelli e smoothing

> **Commit suggerito**: `feat(engine): add score aggregation with safety cap, hysteresis levels and smoothing`

**Obiettivo**: aggregare i tre pilastri nello score 0-100 unico: media pesata con rinormalizzazione sui pilastri disponibili, applicazione del cap di sicurezza della muffa, calcolo della confidenza, smoothing asimmetrico nel tempo, quantizzazione in livelli con isteresi.

**File coinvolti**: `engine/aggregation.py` (nuovo), `tests/test_engine_aggregation.py` (nuovo).

**Attività**:

1. **Costanti del motore in `aggregation.py`** (non modificabili dall'utente — precisazione BOZZA 5):
   - Soglie dei livelli: `EXCELLENT = 85.0`, `GOOD = 70.0`, `MODERATE = 50.0`, `POOR = 35.0` (sotto 35 = `CRITICAL`).
   - Isteresi di livello: `LEVEL_HYSTERESIS = 3.0`.
   - Pesi di confidenza dei sensori: `CONFIDENCE_WEIGHTS = {"temperature": 0.35, "humidity": 0.35, "co2": 0.20, "outdoor": 0.10}`.
2. **`engine/aggregation.py`**:
   - `calculate_raw_score(thermal: PillarResult, humidity: PillarResult, air: PillarResult, weights: Weights) -> float | None`:
     - Regola di computabilità (approvata BOZZA 3): serve **almeno uno tra termico e igrometrico** disponibile. Se entrambi sono non disponibili → ritorna `None` (score `unknown`).
     - Raccoglie i pilastri disponibili e i rispettivi pesi configurati (`weights.thermal`, `weights.humidity`, `weights.air`).
     - Rinormalizzazione: `somma_pesi = sum(pesi_disponibili)`; se `somma_pesi == 0` → `None`.
     - `raw = sum(score_i * peso_i) / somma_pesi`.
   - `apply_safety_cap(score: float | None, safety: SafetyResult) -> tuple[float | None, float | None]`:
     - se `score is None`: ritorna `(None, None)`.
     - se `safety.applied_cap is not None`: ritorna `(min(score, safety.applied_cap), safety.applied_cap)`.
     - altrimenti: ritorna `(score, None)`.
   - `calculate_confidence(snapshot: AreaSnapshot, expected: ExpectedInputs) -> float`:
     - Se nessun input è atteso (`expected` tutto False): calcola la confidenza sui disponibili effettivi rispetto a un set standard (T+RH=0.70, CO₂=0.20, out=0.10).
     - Altrimenti: somma dei pesi dei sensori effettivamente presenti divisa per la somma dei pesi dei soli sensori attesi (`expected`). Confidenza sempre in [0.0, 1.0].
   - `smooth_score(prior_smoothed: float | None, current_capped: float | None, dt: timedelta | None, applied_cap: float | None, config: EngineConfig) -> float | None` (firma aggiornata in BOZZA 6: include `applied_cap` — la BOZZA 5 dichiarava l'invariante del cap sullo smoothed ma non passava il cap alla funzione):
     - se `current_capped is None`: ritorna `None`.
     - se `prior_smoothed is None` o `dt is None` o `dt.total_seconds() <= 0`: ritorna `current_capped`.
     - se `current_capped < prior_smoothed` (peggioramento): `τ = config.smoothing_tau_down` (5 min — reazione rapida).
     - se `current_capped >= prior_smoothed` (miglioramento): `τ = config.smoothing_tau_up` (20 min — recupero graduale).
     - `α = 1 − exp(−Δt / τ)`; `smoothed = prior_smoothed + α·(current_capped − prior_smoothed)`.
     - ⚠️ **Invariante del cap** (precisazione BOZZA 5): anche il valore smoothed è vincolato al cap di sicurezza attivo: se `applied_cap` esiste, `smoothed = min(smoothed, applied_cap)`. La sicurezza non viene mai violata dall'inerzia dello smoothing.
   - `quantize_level(score: float | None, prior_level: ScoreLevel | None, hysteresis: float = 3.0) -> ScoreLevel`:
     - se `score is None`: ritorna `ScoreLevel.UNKNOWN`.
     - Se `prior_level is None` o `prior_level == ScoreLevel.UNKNOWN`: assegnazione diretta secondo le soglie standard (≥85 EXCELLENT, ≥70 GOOD, ≥50 MODERATE, ≥35 POOR, altrimenti CRITICAL).
     - Con `prior_level` valido: applica l'isteresi simmetrica:
       - per salire al livello superiore, serve `score ≥ soglia_superiore + hysteresis`.
       - per scendere al livello inferiore, serve `score < soglia_inferiore − hysteresis`.
       - nella fascia di isteresi [soglia − 3, soglia + 3], il livello precedente viene **mantenuto** (anti-flapping).
   - `collect_issues(thermal: PillarResult, humidity: PillarResult, air: PillarResult, safety: SafetyResult) -> list[str]`:
     - Raccoglie issue leggibili dalla macchina per diagnostica e automazioni: es. `thermal_cold`, `thermal_hot`, `humidity_dry`, `humidity_humid`, `mold_risk_medium`, `mold_risk_high`, `co2_high`, `co2_critical`, `condensation_risk`.
3. **Test** (`test_engine_aggregation.py`):
   - Rinormalizzazione pesi: solo T (score 80) e RH (score 60) con pesi 0.40/0.30/0.30 → somma pesi 0.70 → score raw = (80·0.4 + 60·0.3)/0.7 = 50/0.7 ≈ 71.43.
   - Core mancante: né T né RH → score raw = None, level = UNKNOWN, anche se c'è CO₂.
   - Cap di sicurezza muffa:
     - ambiente perfetto (T=100, RH=100, CO₂=100 → raw 100), ma muffa HIGH (cap 34) → score capped = 34, level = CRITICAL.
     - muffa MEDIUM (cap 69) con raw 90 → score capped = 69, level = MODERATE (non può mai risultare GOOD).
     - muffa low → nessun cap applicato.
   - Confidenza:
     - solo T+RH configurati ed entrambi presenti → confidenza 1.0 (100% dell'atteso).
     - T+RH+CO₂ attesi ma CO₂ mancante → confidenza = (0.35+0.35)/(0.35+0.35+0.20) = 0.70/0.90 ≈ 0.78.
   - Smoothing asimmetrico:
     - crollo termico: risposta rapida con τ = 5 min.
     - riscaldamento: risposta lenta con τ = 20 min.
     - cap applicato anche al valore smoothed durante il transitorio.
   - Isteresi di livello:
     - score che sale da 68 a 71 resta MODERATE (soglia 70 + isteresi 3 = 73 per salire a GOOD).
     - score che scende da 72 a 68 resta GOOD (soglia 70 − isteresi 3 = 67 per scendere a MODERATE).
     - flapping simulato a 69.5–70.5 non produce cambi di stato.
   - Issues machine-readable complete e coerenti.

**Criteri di accettazione**:
- [ ] Aggregazione pesata con rinormalizzazione corretta e testata sui sottoinsiemi di pilastri.
- [ ] Invariante del cap verificata: `score_raw` e `score` non superano mai `applied_cap`.
- [ ] Anti-flapping dei livelli verificato con test su transizioni su/giù.
- [ ] Smoothing asimmetrico matematicamente conforme alle costanti di tempo.
- [ ] Confidenza coerente con gli input attesi.
- [ ] `make test` e `make lint` passano.

### Fase 6 — Advice unificata, `suggested_action` e allineamento docs

> **Commit suggerito**: `feat(engine): unify advice evaluation, wire suggested_action and align docs`

**Obiettivo**: portare l'intera logica di advice e alerts nel nuovo package `engine/advice.py`, cablare definitivamente l'azione primaria suggerita (`suggested_action`), e **revisionare la documentazione in `docs/`** per allinearla all'architettura aggiornata (richiesta utente).

**File coinvolti**: `engine/advice.py` (nuovo), `docs/decision_model.md` (aggiornamento), `docs/area_sensors.md` (aggiornamento preliminare), `tests/test_engine_advice.py` (nuovo).

**Attività**:

1. **`engine/advice.py`**:
   - `evaluate_advice(...) -> AreaAdvice`: porting fedele della semantica di `legacy.evaluate_area_advice`:
     - Riscaldamento: `HEATING` se `temp < min_comfortable_temp` e `heating != ON`; `OK` altrimenti (o se riscaldamento già ON); `UNKNOWN` se temp assente.
     - Raffrescamento: `COOLING` se `temp > max_comfortable_temp` e `cooling != ON`; `OK` altrimenti; `UNKNOWN` se temp assente.
     - Deumidificazione: `DEHUMIDIFICATION` se `humidity > max_comfortable_hum` oppure `mold_risk in (MEDIUM, HIGH)` e `dehumidification != ON`; `OK` altrimenti; `UNKNOWN` se humidity assente.
     - Ventilazione e finestra: semantica identica basata sul delta di umidità assoluta vs esterno e durata di apertura (`max_open_duration`), con trigger aggiuntivo se `co2_ppm > co2_advice_threshold`.
   - `evaluate_alerts(...) -> AreaAlerts`: porting della logica alert, ma **agganciata al nuovo `SafetyResult.mold_risk`** derivato dall'integrale (Decisione #4 approvata): il vocabolario resta `Level`/`MoldRisk`/`Ventilation`.
   - `evaluate_ventilation_advice(...) -> str`: porting fedele della logica ventilate/avoid/neutral/unknown dal delta di umidità assoluta vs esterno (precisazione BOZZA 6: resta una funzione distinta in `advice.py` — alimenta `AreaEvaluation.ventilation_advice` e la Priorità 3 di `suggested_action`; senza di essa la composizione della Fase 7 dovrebbe richiamare il legacy).
   - `evaluate_suggested_action(...) -> str`: **cablaggio definitivo del modello decisionale a priorità** ([docs/decision_model.md](../../docs/decision_model.md)), risolvendo la criticità storica (era definito ma mai esposto a runtime):
     - **Priorità 1 — Rischio muffa critico**: se `safety.mold_risk == MoldRisk.HIGH` (da integrale o fast path) → `"dehumidify_or_heat"`.
     - **Priorità 2 — Temperatura critica**: se `temp < config.min_critical_temp` → `"heating"`; se `temp > config.max_critical_temp` → `"cooling"`.
     - **Priorità 3 — Ventilazione consigliata**: se `ventilation_advice == "ventilate"` (da delta umidità assoluta o CO₂) → `"ventilate"`.
     - **Priorità 4 — Comfort ottimale**: se temperatura e umidità sono nella fascia comfort e `mold_risk == MoldRisk.LOW` → `"none"`.
     - **Priorità 5 — Standby / Monitoraggio**: deviazioni minori che non minacciano struttura né comfort critico → `"monitor"`.
     - Se i dati essenziali mancano → `"unknown"`.
     - Vocabolario esposto conforme alla documentazione: `none`, `monitor`, `ventilate`, `heating`, `cooling`, `dehumidify_or_heat`, `unknown` (precisazione BOZZA 5).
2. **Revisione e allineamento di `docs/`** (richiesta utente — la documentazione è obsoleta e va allineata):
   - **`docs/decision_model.md`**:
     - Aggiornare la Matrice delle Priorità: chiarire che la Priorità 1 è alimentata dall'**integrale di esposizione muffa** (non da una semplice soglia istantanea RH) e dal fast path.
     - Allineare i nomi degli stati e dei campi ai contratti del nuovo engine (`EngineConfig`, `AreaSnapshot`, `SafetyResult`).
     - Documentare la distinzione architetturale: `suggested_action` è l'azione singola prioritaria dell'engine, mentre `AreaAdvice` contiene i dettagli per ciascun sottosistema (finestra, riscaldamento, raffrescamento, deumidificazione).
   - **`docs/area_sensors.md`** (aggiornamento preliminare, che sarà completato in Fase 8 con il sensore score):
     - Correggere l'introduzione: l'integrazione oggi non espone 5 entità, ma una suite estesa per area.
     - Documentare l'attributo `suggested_action` che verrà aggiunto al sensore advice in Fase 7/8.
3. **Test** (`test_engine_advice.py`):
   - Parità semantica completa con `tests/test_engine.py` per `AreaAdvice` e `AreaAlerts`.
   - Test dettagliati della matrice delle priorità di `suggested_action`:
     - P1 prevarica P2, P3, P4: se muffa HIGH, ritorna `dehumidify_or_heat` anche se la temperatura è confortevole o critica.
     - P2 prevarica P3: se temperatura < 16 °C e ventilazione utile, consiglia `heating` e non `ventilate`.
     - P3 prevarica P4: comfort termico ok ma umidità/CO₂ richiedono ricambio → `ventilate`.
     - P4: tutti i parametri in comfort → `none`.
     - P5: lievi scostamenti → `monitor`.
     - Dati mancanti → `unknown`.
   - Modulazione presenza (tattica #7): verificare che l'engine rispetti il flag di presenza se passato (priorità degli alert non alterata, ma documentata).

**Criteri di accettazione**:
- [ ] `AreaAdvice` e `AreaAlerts` mantengono il comportamento del legacy testato a parità.
- [ ] `suggested_action` implementato rigorosamente secondo la matrice a 5 priorità di `decision_model.md`.
- [ ] `docs/decision_model.md` completamente revisionato e coerente con il nuovo engine.
- [ ] `docs/area_sensors.md` revisionato e ripulito dalle incongruenze storiche.
- [ ] `make test` e `make lint` passano.

**Fasi 7-9 (scheletro — specifica nell'Iterazione 6):**
- **Fase 7 — Integrazione `evaluate()` e migrazione del coordinator**: composizione di pilastri, aggregazione e advice nell'unico punto d'ingresso; persistenza dell'`EngineState`; il flusso HA passa interamente dal nuovo engine; zero cambiamenti visibili per l'utente (salvo divergenze approvate).
- **Fase 8 — Sensore score, traduzioni, documentazione**: entità `sensor.comfort_<area>_score`, attributi, en+it, docs, diagnostics.
- **Fase 9 — Consolidamento legacy** *(richiede approvazione esplicita)*: rimozione del modulo legacy, porting completo dei test.

---

## 📈 Stato di Avanzamento

- [ ] Fase 1 — Package `engine/`, contratti dati e adapter puro — *(specifica dettagliata in BOZZA 4 — confermata)*
- [ ] Fase 2 — Pilastro termico — *(specifica dettagliata in BOZZA 4 — confermata)*
- [ ] Fase 3 — Pilastro umidità + sicurezza muffa — *(specifica dettagliata in BOZZA 4 — confermata)*
- [ ] Fase 4 — Pilastro qualità dell'aria — *(specifica dettagliata in BOZZA 5 — in attesa di conferma)*
- [ ] Fase 5 — Aggregazione — *(specifica dettagliata in BOZZA 5 — in attesa di conferma)*
- [ ] Fase 6 — Advice unificata + `suggested_action` + docs — *(specifica dettagliata in BOZZA 5 — in attesa di conferma)*
- [ ] Fase 7 — Integrazione e migrazione coordinator — *(specifica differita all'Iterazione 6)*
- [ ] Fase 8 — Sensore score, traduzioni, documentazione — *(specifica differita all'Iterazione 6)*
- [ ] Fase 9 — Consolidamento legacy — *(specifica differita all'Iterazione 6)*

### Note di avanzamento

- **BOZZA 1 (2026-09-24)** — prima stesura: strategia di massima, scelte fondative, scheletro delle fasi e decisioni aperte. Nessuna implementazione avviata.
- **BOZZA 2 (2026-09-24)** — decisioni strategiche approvate dall'utente (PMV/PPD con analisi di applicabilità e ladder di degradazione; media pesata + cap; score ambiente puro; integrale muffa approvato come cambiamento comportamentale; score home differito; sostituzione `engine.py` → package `engine/` con aggiornamento AGENTS.md). Aggiunta la mappa completa sensore → ruolo. Nessuna implementazione avviata.
- **BOZZA 3 (2026-09-24)** — contratti dati definitivi proposti (`AreaSnapshot`, `EngineConfig`, `EngineState`, `AreaEvaluation`, `PillarResult`, `SafetyResult`, `ScoreLevel`, API `evaluate()`) e valori numerici di default con razionale (curve PMV/RH/DP/CO₂, pesi, cap muffa, livelli, smoothing asimmetrico, integrale di esposizione, confidenza). **In attesa di conferma dell'utente.** Nessuna implementazione avviata.
- **BOZZA 4 (2026-09-24)** — specifica dettagliata delle Fasi 1-3 (obiettivo, file, attività, test, criteri di accettazione). Tre precisazioni emerse durante la specifica: (1) **correzione formula**: lo score termico è `(100 − PPD)/0.95` — la BOZZA 3 sottraeva due volte il minimo PPD=5; (2) **integrazione ai contratti**: aggiunto `EngineState.mold_risk: MoldRisk | None = None`, richiesto dall'isteresi del rischio muffa; (3) **spostamento del file**: `mv` e non `git mv` (che implicherebbe staging, vietato ex AGENTS.md; la detection del rename è a commit-time). **Confermata dall'utente**, precisazioni incluse. Nessuna implementazione avviata.
- **BOZZA 5 (2026-09-24)** — specifica dettagliata delle Fasi 4-6 (aria, aggregazione, advice + `suggested_action` cablato). Sei precisazioni emerse durante la specifica, da confermare: (1) **cap e smoothing**: il cap muffa è applicato sia allo score raw sia al smoothed — invariante `score ≤ applied_cap` sempre (la BOZZA 3 non fissava l'ordine); (2) **costanti del motore**: soglie dei livelli (85/70/50/35) e pesi di confidenza (0.35/0.35/0.20/0.10) sono costanti del modulo `aggregation.py`, non campi `EngineConfig`; (3) **EMA CO₂ senza lettura**: tenuta ferma (nessun target verso cui decadere), pilastro unavailable; alla ripresa la lettura fresca domina rapidamente; (4) **vocabolario muffa**: `low/medium/high` ovunque (safety e alerts) — la Fase 3 diceva "ok" in tre punti, corretto; alerts.mold passa da ok/medium/high/unknown a low/medium/high, conseguenza diretta della Decisione #4; (5) **`min_critical_temp`/`max_critical_temp`**: aggiunti a `EngineConfig` e alla mappa della Fase 1 — chiavi options esistenti, richieste da `suggested_action` che si cabilia in Fase 6; (6) **vocabolario `suggested_action`**: quello del modello decisionale (`dehumidify_or_heat/heating/cooling/ventilate/none/monitor` + `unknown`), non quello di `AreaAdvice.action` come scritto nel commento dei contratti — commento corretto. Due adattamenti dichiarati: la Priorità 1 usa il rischio dell'**integrale** (`safety.mold_risk == HIGH`, non la RH istantanea) e la Priorità 3 considera anche la CO₂ elevata (il legacy non cablato non la considerava). Inoltre: **revisione e allineamento di `docs/`** (richiesta utente) assegnata alla Fase 6. Nessuna implementazione avviata.

---

## 🔄 Ciclo di Affinamento (come procedono le iterazioni)

1. **Iterazione 1** — ✅ completata (BOZZA 1): strategia di massima e scelte fondative.
2. **Iterazione 2** — ✅ completata (BOZZA 2): decisioni strategiche approvate e mappatura sensore → ruolo.
3. **Iterazione 3** — ✅ completata e confermata (BOZZA 3): contratti dati e valori numerici di default.
4. **Iterazione 4** — ✅ completata e confermata (BOZZA 4): specifica dettagliata delle Fasi 1-3.
5. **Iterazione 5** — ✅ proposta completata (BOZZA 5): specifica dettagliata delle Fasi 4-6 — **in attesa di conferma utente**.
6. **Iterazione 6** — specifica dettagliata delle Fasi 7-9 (integrazione `evaluate()`, sensore score, consolidamento legacy), dopo la conferma della BOZZA 5.
7. **Esecuzione** — una fase per sessione, ciascuna dopo la conferma della propria specifica.

Nessuna fase viene implementata prima che la sua specifica sia approvata dall'utente.

---

## ⚖️ Decisioni Aperte (tattiche — da decidere nelle iterazioni successive)

1. Pesi dei pilastri: **come esporli** in UI — il contratto già li prevede in `EngineConfig`; resta aperto se configurarli via Options Flow, override per-area già esistenti, o nuove number entity (o non esporli in v1).
2. ✅ Livelli discreti — confermati (cinque livelli 85/70/50/35, isteresi 3, come costanti del motore non-opzioni; conferma BOZZA 4).
3. ✅ Smoothing — confermato (EMA asimmetrico, τ 5 min peggioramento / 20 min miglioramento; conferma BOZZA 4).
4. ✅ Curve e cap — confermati (tabelle di default della sezione "Valori di Default"; conferma BOZZA 4).
5. Forma dell'entità score: sensore numerico con livello come attributo (proposta) o sensore di livello separato?
6. Stagionalità dell'abbigliamento (clo): automatica dalla temperatura esterna o fissa configurabile? (`EngineConfig.clo` è già risolto dal builder: la decisione riguarda solo il builder.)
7. Meccanismo con cui la presenza modula l'urgenza degli advice (es. soglie CO₂ più strette quando la stanza è occupata).
8. Persistenza dell'EngineState oltre i reload dell'entry (proposta: no per ora, limitazione documentata).
9. Esposizione di `suggested_action` come attributo del sensore advice (proposta: sì; il vocabolario è stato fissato in BOZZA 5 — resta da decidere l'esposizione in Fase 8).
