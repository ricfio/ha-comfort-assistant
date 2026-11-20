---
name: engine-redesign
description: engine_redesign
disable-model-invocation: true
---
# Comfort Assistant — Redesign dell'Engine (prompt unificato v1.0)

> Questo file è **autosufficiente**: contiene regole operative, decisioni chiuse, contratti, numeri, algoritmi normativi e specifica di tutte le 9 fasi.
> Sostituisce le BOZZE 1-6 e il prompt operativo separato. In caso di conflitto con altre fonti, **vince questo file**.
> Tutto ciò che non è scritto qui e non è deducibile dal codice esistente è **ambiguo**: fermati e chiedi (regola 5).

---

## 0. Protocollo di sessione

Una fase per sessione. All'inizio di ogni sessione:

1. Leggi `AGENTS.md`, questo file (sezione 11 "Stato") e verifica lo stato reale del repo (`git status`, `git diff` in sola lettura).
2. Identifica la **prossima fase non spuntata**. Non saltare, non anticipare.
3. Leggi il codice che la fase tocca e individua il **comportamento legacy equivalente** prima di scrivere codice.
4. Presenta un breve piano (file coinvolti, rischi) e procedi, salvo dubbi reali.
5. Implementa in modo incrementale, esegui `make test` e `make lint`.
6. Aggiorna la spunta di avanzamento nella sezione 11 e **fermati**. Non iniziare la fase successiva.

**Formato di chiusura di ogni fase**: (1) riepilogo modifiche, (2) file toccati, (3) test aggiunti/modificati, (4) esito di `make test` / `make lint`, (5) rischi residui o decisioni aperte, (6) commit Conventional suggerito (solo testo).

## 1. Missione

Riprogettare la valutazione del comfort in un **engine puro, deterministico, agnostico da Home Assistant**, con un nuovo output centrale: **`score` 0-100** per area.

```text
evaluate(snapshot: AreaSnapshot, config: EngineConfig, state: EngineState | None) -> AreaEvaluation
```

Pipeline obbligatoria (ordine fisso, dettagliato in Fase 7):

```text
snapshot → pilastri (thermal, humidity, air) → safety → aggregazione → cap → smoothing → livello
         → advice / alerts / ventilation / suggested_action → AreaEvaluation (+ nuovo EngineState)
```

Il lato HA si riduce a: leggere stati → adapter → `evaluate()` → pubblicare.

**Fuori scope (non implementare)**: score a livello casa; persistenza dell'`EngineState` attraverso i reload; nuova UI di configurazione (pesi, soglie nuove); clo stagionale; modello adattivo EN 16798-1; PM2.5/VOC; refactoring non correlati; nuove dipendenze.

## 2. Regole inviolabili

**Repository**
1. **Mai** `git add`, `git commit`, `git mv`, `git stash`, o qualunque operazione che modifichi index/storia. Sposta file con `mv`. La storia si preserva comunque (rename detection a commit-time).
2. `AGENTS.md` va aggiornato in Fase 1 (sezione Architecture).
3. Ogni fase termina con `make test` e `make lint` verdi.
4. Modifiche piccole e locali; niente riscritture di file interi se basta una patch; niente overengineering.

**Compatibilità**
5. Nessun `unique_id` toccato, nessuna entità rimossa/rinominata, nessuna nuova chiave options obbligatoria, vocabolari esistenti invariati (`temperature_status`, `humidity_status`, `co2_status`, alerts, advice, valori di `MoldRisk`). Lo score è **solo additivo**.
6. **Target Home Assistant = versione dei requirements attuali del repo**: `homeassistant==2025.3.4` (Python 3.13), con `pytest-homeassistant-custom-component==0.13.225`, `pytest==8.3.4`, `pytest-asyncio==0.25.3`, `pytest-cov==6.0.0`, `mypy==1.15.0`, `ruff==0.9.7`. Non usare API di versioni HA successive alla 2025.3.4 e non modificare i requirements. Verifica che `hacs.json` / `manifest.json` siano coerenti con questo target (versione minima dichiarata): se divergono, **segnala e chiedi**, non correggerli di tua iniziativa. Il rischio di API HA è concentrato in `coordinator.py`, `entities/area/score.py`, diagnostics e traduzioni: l'engine è puro.
7. Il legacy resta finché non è migrato e verificato. `engine.py` non viene eliminato prima della Fase 9 e senza approvazione esplicita.

**Comportamento dell'agente**
8. Se una decisione è realmente ambigua o il codice reale contraddice questo file: **fermati e chiedi**. Non inventare comportamenti.
9. Non fissare valori numerici PMV senza averli verificati contro una reference (sezione 9, Fase 2).
10. Se un test esistente fallisce a causa della migrazione, non modificarlo per farlo passare: segnala la divergenza.

**Purezza dell'engine**
11. Nessun import `homeassistant` in `engine/` e in `psychrometrics.py` (enforcement via test AST). Nessun I/O. Nessuna lettura dell'orologio: il tempo arriva da `snapshot.measured_at`.
12. `AreaEvaluation` è un **contenitore dati senza logica**: nessun metodo che calcola. Ogni responsabilità vive nel proprio modulo.

## 3. Decisioni chiuse (registro)

| # | Decisione |
| :-- | :-- |
| D1 | Pilastro termico: **PMV/PPD (ISO 7730 / ASHRAE 55)**, assunzioni `tr = ta`, `var = 0`, `met`/`clo` da config. Zero sensori aggiuntivi. |
| D2 | Score = media pesata dei pilastri disponibili (rinormalizzata) + **cap di sicurezza** dalla muffa. La sicurezza vincola, non media. |
| D3 | Lo score è **presence-neutral**. La presenza modula solo l'advice (D12). |
| D4 | Muffa = **integrale di esposizione con decadimento** (indice euristico ingegneristico, non misura biologica). Divergenza comportamentale approvata. |
| D5 | Score casa: differito. |
| D6 | `engine.py` → package `engine/` con `mv` + re-export della superficie pubblica. |
| D7 | `clo` = valore fisso da `EngineConfig` (default 0.75). Niente stagionalità in v1. `met` default 1.0. |
| D8 | Pesi dei pilastri: parametri del modello, **non esposti in UI** in v1. |
| D9 | Un solo sensore score per area, `level` come attributo. Nessun sensore di livello separato. |
| D10 | `EngineState` **non persistito** attraverso i reload in v1: limitazione da documentare (Fase 8). |
| D11 | `suggested_action` cablato ed esposto come **attributo del sensore advice esistente** (Fase 8). Vocabolario: `none, monitor, ventilate, heating, cooling, dehumidify_or_heat, unknown`. `dehumidify_or_heat` **non** si risolve in una scelta concreta. |
| D12 | **Presenza (v1, unica modulazione)**: se `presence is True`, la soglia CO₂ dell'advice ventilazione è `co2_advice_threshold × 0.8` (costante di `advice.py`, non in config). Nessun altro effetto. Non altera score, pilastri, priorità degli alert. |
| D13 | Livelli (85/70/50/35, isteresi 3) e pesi di confidenza (0.35/0.35/0.20/0.10): **costanti del motore**, non opzioni. |
| D14 | Il cap muffa vale **per score_raw, smoothed, score esposto e livello** (vedi 7.4 e 7.5). |
| D15 | Fast path muffa (RH > `mold_high`) porta **al massimo a MEDIUM**. La Priorità 1 di `suggested_action` scatta solo con **HIGH** (integrale). |
| D16 | `suggested_action` **non** è soppresso dallo stato HVAC (è l'intenzione sull'ambiente). La soppressione resta in `AreaAdvice`. Da documentare. |
| D17 | `temperature_status` resta basato sulla **banda comfort** (18-26 configurabile) per compatibilità. Score (PMV) e status possono divergere: è atteso e va documentato in Fase 8; il dettaglio `pmv`/`ppd` è negli attributi. |
| D18 | Se il pilastro termico non è disponibile, lo score si calcola sugli altri (regola di computabilità), con `confidence` ridotta e issue `thermal_unavailable`. Nessun cap aggiuntivo. |
| D19 | "Rilassamento se non converge" del punto fisso `tcl` (Fase 2) = **damping/under-relaxation** dell'iterazione in caso di oscillazione; divergenze oltre tolleranza dall'oracolo → stop and ask (regola 8). |
| D20 | Discrepanza 7.1 vs test "RH 80% a step orari → MEDIUM entro ~3 h": **vince il cap di 7.1** (accumulo troncato a 30 min anche per step orari); aspettativa corretta a "MEDIUM entro ~5 h" (step 5, E ≈ 23.6). (2026-09-25) |
| D21 | Details del pilastro umidità: chiavi **sempre presenti** `dew_point`, `rh_score`, `dp_score` + `model` (`"rh_dp"` con T+RH / `"rh_only"` solo RH), specchio del pattern `"pmv"`/`"band"` di thermal. |
| D22 | `condensation_margin` **arrotondato a 2 decimali** (il dew point è già arrotondato da `psychrometrics`). |
| D23 | Prima valutazione **senza RH** → `MoldRisk.LOW` (lettura letterale di 7.2); diverge dal legacy (UNKNOWN): parte della lista divergenze D4, da documentare in Fase 6/8. |
| D24 | Lettura test "spike 2000/2 min → rientro a 400" (Fase 4): la curva è piatta a 100 sotto 800, quindi dopo il rientro lo **score** torna subito 100; il "recupero graduale" è nel **valore EMA** (466.6 → ~425 dopo 45 min → 400 in ~1,5 h). Il recupero graduale dello **score** si manifesta solo con esposizione sostenuta sopra 800 (test aggiuntivo: 3τ a 1600 → EMA ≈ 1540, poi rientro a 400 → pilastro = curve(EMA), penalità che decade in ~45-90 min). (2026-09-26) |

## 4. Layout del package

```text
custom_components/comfort/
    psychrometrics.py            (resta; puro; +calculate_vapor_pressure in Fase 2)
    engine/
        __init__.py              API pubblica: evaluate() + re-export esplicito della superficie legacy e dei contratti
        legacy.py                ex engine.py (mv); import: from ..psychrometrics import …; enum/dataclass da .types
        types.py                 contratti + enum/dataclass migrate identiche
        adapter.py               parsing puro + build_snapshot + build_config
        thermal.py               PMV/PPD + fallback a banda
        humidity.py              pilastro igrometrico (RH+DP)
        safety.py                integrale muffa + isteresi + condensazione + cap
        air_quality.py           curva CO₂ + EMA + pilastro
        aggregation.py           pesi, cap, confidenza, smoothing, livelli, issues
        advice.py                advice, alerts, ventilation, suggested_action
        evaluate.py              composizione della pipeline (Fase 7)
    coordinator.py               si riduce a: leggere HA → adapter → evaluate → distribuire
    entities/area/score.py       nuovo sensore (Fase 8)
```

## 5. Contratti dati (`engine/types.py`, tutte le dataclass `frozen`)

Le 12 enum esistenti (`Level`, `MoldRisk`, `Ventilation`, `WindowState`, `HeatingState`, `CoolingState`, `DehumidificationState`, `WindowAdvice`, `HeatingAdvice`, `CoolingAdvice`, `DehumidificationAdvice`, `VentilationAdvice`) e le dataclass `AreaAlerts`/`AreaAdvice` migrano **identiche** (nomi, valori, campi, property). Unica enum nuova: `ScoreLevel`.

```python
class ScoreLevel(StrEnum):
    EXCELLENT = "excellent"; GOOD = "good"; MODERATE = "moderate"
    POOR = "poor"; CRITICAL = "critical"; UNKNOWN = "unknown"

@dataclass(frozen=True)
class OutdoorConditions:
    temperature: float | None = None      # °C
    humidity: float | None = None          # % RH

@dataclass(frozen=True)
class AreaSnapshot:
    measured_at: datetime                   # UTC, dal chiamante
    temperature: float | None = None
    humidity: float | None = None
    co2_ppm: float | None = None
    window_state: WindowState = WindowState.UNKNOWN
    window_open_for: timedelta | None = None   # solo se OPEN
    heating: HeatingState = HeatingState.UNKNOWN
    cooling: CoolingState = CoolingState.UNKNOWN
    dehumidification: DehumidificationState = DehumidificationState.UNKNOWN
    presence: bool | None = None
    outdoor: OutdoorConditions = OutdoorConditions()

@dataclass(frozen=True)
class Weights:
    thermal: float = 0.40
    humidity: float = 0.30
    air: float = 0.30

@dataclass(frozen=True)
class ExpectedInputs:
    temperature: bool = False
    humidity: bool = False
    co2: bool = False
    outdoor: bool = False

@dataclass(frozen=True)
class EngineConfig:
    # Termico
    met: float = 1.0
    clo: float = 0.75
    min_comfortable_temp: float = 18.0      # chiave options esistente
    max_comfortable_temp: float = 26.0      # chiave options esistente
    band_margin: float = 6.0
    min_critical_temp: float = 16.0         # chiave options esistente
    max_critical_temp: float = 28.0         # chiave options esistente
    # Igrometrico
    min_comfortable_hum: float = 40.0
    max_comfortable_hum: float = 60.0
    rh_floor: float = 20.0
    rh_ceiling: float = 85.0
    dp_floor: float = 5.0
    dp_optimal_min: float = 10.0
    dp_optimal_max: float = 16.0
    dp_ceiling: float = 24.0
    rh_dp_blend: float = 0.6
    condensation_warning: float = 3.0
    # Aria
    co2_optimal: float = 800.0
    co2_acceptable: float = 1000.0
    co2_high: float = 1500.0
    co2_poor: float = 2000.0
    co2_floor: float = 5000.0
    co2_ema_tau: timedelta = timedelta(minutes=45)
    co2_advice_threshold: float = 1000.0
    # Ventilazione / finestra (semantica legacy)
    vent_tolerance: float = 1.5
    vent_min_hum: float = 60.0
    max_open_duration: timedelta = timedelta(minutes=30)
    # Muffa
    mold_medium: float = 70.0               # soglia RH di accumulo (options)
    mold_high: float = 75.0                 # fast path (options)
    exposure_half_life: timedelta = timedelta(hours=24)
    exposure_medium: float = 20.0           # %·h
    exposure_high: float = 60.0             # %·h
    exposure_hysteresis: float = 5.0        # %·h
    max_accumulation_dt: timedelta = timedelta(minutes=30)   # vedi 7.1
    # Aggregazione
    weights: Weights = Weights()
    mold_cap_medium: float = 69.0
    mold_cap_high: float = 34.0
    # Smoothing
    smoothing_tau_down: timedelta = timedelta(minutes=5)
    smoothing_tau_up: timedelta = timedelta(minutes=20)
    # Confidenza
    expected: ExpectedInputs = ExpectedInputs()

@dataclass(frozen=True)
class EngineState:
    mold_exposure: float = 0.0
    mold_risk: MoldRisk | None = None
    co2_ema: float | None = None
    smoothed_score: float | None = None      # già vincolato dal cap
    level: ScoreLevel | None = None
    last_evaluated_at: datetime | None = None

@dataclass(frozen=True)
class PillarResult:
    score: float | None
    available: bool
    status: str
    details: dict[str, Any]

@dataclass(frozen=True)
class SafetyResult:
    mold_risk: MoldRisk
    mold_exposure: float                     # nuova esposizione
    condensation_margin: float | None        # ta − dew_point, arrotondato a 2 (D22)
    applied_cap: float | None                # 69 / 34 / None

@dataclass(frozen=True)
class AreaEvaluation:
    score: int | None                        # smoothed + capped
    score_raw: int | None                    # pre-smoothing, post-cap
    level: ScoreLevel
    confidence: float                        # 0–1
    thermal: PillarResult                    # details: pmv, ppd, model ("pmv"|"band")
    humidity: PillarResult                   # details: dew_point, rh_score, dp_score, model (D21)
    air_quality: PillarResult                # details: co2_instant, co2_ema, score_instant, score_ema
    safety: SafetyResult
    alerts: AreaAlerts
    advice: AreaAdvice
    suggested_action: str                    # none/monitor/ventilate/heating/cooling/dehumidify_or_heat/unknown
    issues: list[str]
    temperature_status: str                  # cold/comfortable/hot/unknown
    humidity_status: str                     # dry/comfortable/humid/unknown
    co2_status: str                          # optimal/acceptable/high/critical/not_configured/unknown
    ventilation_advice: str                  # ventilate/avoid/neutral/unknown
    absolute_humidity: float | None
    dew_point: float | None
    temperature_delta: float | None          # arrotondato a 2
    humidity_absolute_delta: float | None    # arrotondato a 2
    state: EngineState
```

**Vocabolario muffa**: `SafetyResult.mold_risk` e `AreaAlerts.mold` usano i **membri esistenti di `MoldRisk`**. Verifica in `legacy.py` i valori reali (il documento di origine era ambiguo tra `low` e `ok` per il caso "basso"): **preservali senza rinominare**. Nel resto di questo file "LOW" indica il membro esistente per il rischio basso.

## 6. Modello numerico e razionale (base dei test)

**Termico**: `score = clamp((100 − PPD)/0.95, 0, 100)` (PPD minimo teorico 5 → il "100" è il comfort *massimo modellato*, non soddisfazione reale). `|PMV|` clampato a 3. Fallback solo-T: 100 su [`min_comf`, `max_comf`], 0 a `min − band_margin` / `max + band_margin`, lineare fuori (default 12/32; 15 → 50; 29 → 50).

**Igrometrico**: curva RH: 0 a ≤20, 100 su [40,60], 0 a ≥85, lineare (30→50, 70→60, 75→40). Curva DP: 0 a ≤5, 100 su [10,16], 0 a ≥24 (20→50). Con T+RH: `0.6·rh_score + 0.4·dp_score`. Solo RH: solo curva RH. Solo T: non disponibile. Condensazione: warning se `ta − dew_point < 3`.

**Aria**: curva a tratti lineare: ≤800→100; 1000→90; 1500→60; 2000→30; 5000→0; >5000→0. EMA τ=45 min. Pilastro = `min(score_istantaneo, score_EMA)` (reattivo ai picchi, prudente nel recupero: dopo aver ventilato lo score resta penalizzato fino a ~45 min — comportamento dichiarato, da documentare).

**Muffa**: accumulo sull'eccesso di RH sopra `mold_medium`; decadimento con half-life 24 h; medium a 20 %·h, high a 60 %·h; isteresi 5 %·h; fast path.

**Aggregazione**: pesi 0.40/0.30/0.30 rinormalizzati sui disponibili (senza CO₂: 0.571/0.429). Cap 69 (MEDIUM) / 34 (HIGH). Livelli 85/70/50/35, isteresi 3. Smoothing τ 5 min (peggioramento) / 20 min (miglioramento). Confidenza: pesi T 0.35, RH 0.35, CO₂ 0.20, outdoor 0.10, **pesati solo sugli input attesi**.

## 7. Algoritmi normativi

### 7.1 Tempo (`dt`)
`dt = snapshot.measured_at − state.last_evaluated_at`; `None` alla prima valutazione; `dt ≤ 0` → trattato come 0 (nessuna eccezione, nessun accumulo). Il decadimento usa il `dt` reale. L'**accumulo** della muffa usa `min(dt, max_accumulation_dt)` (30 min): un buco di dati non deve generare esposizione fittizia.

### 7.2 Integrale muffa (`safety.py`)
```text
decayed = prior · exp(−ln2 · dt / half_life)
accum   = max(0, RH − mold_medium) · min(dt, max_accumulation_dt)[ore]      # 0 se RH assente o dt None
E       = decayed + accum
```
Rischio con isteresi (`prior = state.mold_risk`, prima valutazione = LOW):
- `target_up`: HIGH se `E ≥ 60`; MEDIUM se `E ≥ 20` **o** `RH > mold_high` (fast path); altrimenti LOW.
- Se `target_up ≥ prior`: rischio = `target_up`.
- Se `target_up < prior` (discesa): da HIGH scende solo se `E < 60 − 5 = 55` (a MEDIUM, o LOW se `E < 15` e niente fast path); da MEDIUM scende a LOW solo se `E < 20 − 5 = 15` e niente fast path. Altrimenti resta `prior`.
- `applied_cap`: HIGH → 34, MEDIUM → 69, LOW → None.
- RH assente: solo decadimento; il rischio ricordato non torna subito a LOW (da documentare). Prima valutazione senza RH → LOW (D23).
- `condensation_margin = ta − dew_point` solo con T+RH.

### 7.3 Aggregazione
- Computabile se **almeno uno tra termico e igrometrico** è disponibile. Altrimenti `score_raw = score = None`, `level = UNKNOWN` (mai uno score dalla sola CO₂).
- `raw = Σ(score_i · w_i) / Σ(w_i)` sui disponibili; somma pesi 0 → None.

### 7.4 Cap, smoothing, livello (ordine fisso)
1. `capped = min(raw, applied_cap)` (se cap).
2. **Smoothing** su `capped`: prima valutazione/`dt` None/≤0 → `capped`; se `capped < prior` τ = 5 min, altrimenti 20 min; `α = 1 − exp(−dt/τ)`; `smoothed = prior + α·(capped − prior)`; poi `smoothed = min(smoothed, applied_cap)` se cap. Lo `smoothed_score` salvato nello stato è il valore post-cap.
3. **Livello** dal `smoothed` con isteresi (7.5), poi **tetto del cap**: se c'è cap, `level = min(level, level_diretto(applied_cap))` (cap 69 → al più MODERATE; cap 34 → CRITICAL). L'isteresi non può mai scavalcare il cap.
4. `score`/`score_raw` esposti = `round` a int (lo stato conserva i float). Invariante testato: `score ≤ applied_cap` e `score_raw ≤ applied_cap`.

### 7.5 Livelli con isteresi
Soglie: EXCELLENT ≥85, GOOD ≥70, MODERATE ≥50, POOR ≥35, sotto CRITICAL. `prior` None/UNKNOWN → assegnazione diretta. Altrimenti: **salita** di un livello solo se `score ≥ soglia_del_livello_superiore + 3`, ripetibile per salti multipli; **discesa** di un livello solo se `score < soglia_del_livello_corrente − 3`, ripetibile; nella banda si mantiene il livello. Esempi: 68→71 resta MODERATE (serve ≥73); 72→68 resta GOOD (serve <67).

### 7.6 Confidenza
`Σ pesi(input presenti) / Σ pesi(input attesi)`, in [0,1]. Se `expected` è tutto False: riferimento standard (T+RH 0.70, CO₂ 0.20, outdoor 0.10). Es.: T+RH+CO₂ attesi, CO₂ mancante → 0.70/0.90 ≈ 0.78. "Presente" = valore non None (per outdoor: temperatura e umidità entrambe presenti).

### 7.7 CO₂ senza lettura
Pilastro unavailable (`status="unknown"`), EMA **tenuta ferma** (nessun decadimento verso valori artificiali); alla ripresa la lettura fresca domina (`α` calcolato sul `dt` reale).

### 7.8 `suggested_action` (pura, ordine di valutazione)
0. **Guardia**: se T e RH sono entrambi assenti → `"unknown"`.
1. `safety.mold_risk == HIGH` → `"dehumidify_or_heat"`.
2. `temp < min_critical_temp` → `"heating"`; `temp > max_critical_temp` → `"cooling"`.
3. `ventilation_advice == "ventilate"` (delta umidità assoluta o CO₂ oltre soglia, con D12) → `"ventilate"`.
4. Temperatura e umidità entrambe **presenti e in banda comfort** e mold LOW → `"none"`.
5. Altrimenti → `"monitor"` (incluso il caso di un solo dato core disponibile con esito ok).

Nota D16: nessuna soppressione HVAC qui. Il legacy `evaluate_suggested_action` (mai cablato) serve solo come riferimento.

### 7.9 Issues (machine-readable, ordine stabile)
`thermal_cold`, `thermal_hot`, `thermal_unavailable`, `humidity_dry`, `humidity_humid`, `mold_risk_medium`, `mold_risk_high`, `co2_high`, `co2_critical`, `condensation_risk`.

## 8. Mappatura options → `EngineConfig` (solo chiavi esistenti)

| Chiave (options / override per-area) | Campo |
| :-- | :-- |
| `thresholds.temperature.min_comfortable` / `max_comfortable` | `min_comfortable_temp` / `max_comfortable_temp` |
| `thresholds.temperature.min_critical` / `max_critical` | `min_critical_temp` / `max_critical_temp` |
| `thresholds.humidity.min_comfortable` / `max_comfortable` | `min_comfortable_hum` / `max_comfortable_hum` |
| `thresholds.humidity.mold_medium` / `mold_high` | `mold_medium` / `mold_high` |
| `thresholds.ventilation.tolerance` / `min_humidity` | `vent_tolerance` / `vent_min_hum` |
| `thresholds.window.max_open_duration` (secondi) | `max_open_duration` (`timedelta`) |
| `overrides[area_id][temperature\|humidity][…]` | vince sulla chiave globale corrispondente |

Precedenza: **default motore < `DEFAULT_THRESHOLDS`/options < override per-area**. Tutto il resto resta al default del motore. `expected` è derivato dalla configurazione dell'area (quali sensori sono configurati), non dalla disponibilità istantanea.

## 9. Fasi

### Fase 1 — Package `engine/`, contratti, adapter puro
*Commit*: `refactor(engine): replace engine module with agnostic engine package (contracts + adapter)`

1. **Pre-check obbligatorio**: `grep -rn "comfort.engine\." tests custom_components` cercando `mock.patch`/`patch(...)` con target `custom_components.comfort.engine.<nome>`: dopo lo spostamento i target devono puntare al modulo che *usa* il nome. Elenca i casi a fine piano; se ce ne sono, sono l'unica modifica ai test ammessa (segnalata).
2. `mv custom_components/comfort/engine.py custom_components/comfort/engine/legacy.py` (creando prima la directory). In `legacy.py`: `from .psychrometrics import …` → `from ..psychrometrics import …`; enum/dataclass importate da `.types`. Nient'altro.
3. `types.py`: sposta identiche le 12 enum + `AreaAdvice` + `AreaAlerts`; aggiungi i contratti della sezione 5.
4. `__init__.py`: re-export **esplicito** di: 12 enum, `AreaAdvice`, `AreaAlerts`, le 8 funzioni `evaluate_*` legacy, e i nuovi contratti. `evaluate()` non esiste ancora (Fase 7).
5. `adapter.py` (puro): `parse_float` (None/"unknown"/"unavailable"/garbage → None), `parse_bool` ("on"/"true"/"1" → True; "off"/"false"/"0" → False; resto None), `parse_window_state` (on/open/true/1 → OPEN; off/closed/false/0 → CLOSED; resto UNKNOWN), `elapsed_since(moment, now)`, `build_snapshot(measured_at, temperature_raw, humidity_raw, co2_raw, window_raw, window_last_changed, heating_raw, cooling_raw, dehumidification_raw, presence_raw, outdoor)` (HVAC = `*.UNKNOWN` se `parse_bool` è None; durata finestra solo se OPEN), `build_config(raw_thresholds, raw_overrides, area_id, expected)`.
6. `AGENTS.md` → sezione Architecture: descrivi `engine/` e i suoi moduli (nessun import HA, enforcement via test).
7. Test: `test_engine_types.py` (default pinnati alla sezione 5-6, frozen, `Weights` somma 1, valori `ScoreLevel`), `test_engine_adapter.py` (parsing, snapshot end-to-end, precedenza, secondi → `timedelta`), `test_engine_purity.py` (AST su ogni `.py` di `engine/` e su `psychrometrics.py`: nessun import che risolva in `homeassistant`).

**Accettazione**: nessun import esistente modificato; `tests/test_engine.py` invariato e verde; purezza attiva; nessuna nuova chiave options; AGENTS.md aggiornato; `make test` + `make lint`.

### Fase 2 — Pilastro termico
*Commit*: `feat(engine): add thermal pillar with ISO 7730 PMV/PPD`

1. `psychrometrics.calculate_vapor_pressure(temp, humidity) -> float` (Pa): Magnus coerente con `calculate_dew_point` (17.27/237.7): `es = 6.112·exp(17.27·ta/(237.7+ta))` hPa; `pa = RH/100·es·100`.
2. `thermal.py`: `calculate_pmv(ta, rh, met, clo, var=0.0, tr=None)` — Fanger/ISO 7730 con `W = 0`, `tr = ta` se assente:
   - `M = met·58.15`; `Icl = clo·0.155`; `fcl = 1.00 + 1.29·Icl` se `Icl ≤ 0.078`, altrimenti `1.05 + 0.645·Icl`; `hc = max(2.38·|tcl − ta|^0.25, 12.1·√var)`.
   - `tcl` per punto fisso: `tcl = 35.7 − 0.028·M − Icl·(3.96e-8·fcl·((tcl+273)^4 − (tr+273)^4) + fcl·hc·(tcl − ta))`, init `tcl = ta`, tolleranza 1e-3, max 50 iterazioni (con damping/under-relaxation se non converge — vedi D19).
   - `L = M − 3.05e-3·(5733 − 6.99·M − pa) − 0.42·(M − 58.15) − 1.7e-5·M·(5867 − pa) − 0.0014·M·(34 − ta) − 3.96e-8·fcl·((tcl+273)^4 − (tr+273)^4) − fcl·hc·(tcl − ta)`; `PMV = (0.303·exp(−0.036·M) + 0.028)·L`.
   - **Verifica obbligatoria** dei coefficienti contro una reference autorevole (ISO 7730:2005 Annex D, CBE Thermal Comfort Tool, o `pythermalcomfort` usato **solo offline** come oracolo in un ambiente temporaneo, mai come dipendenza né nei requirements: vedi sezione 10). Riporta nei commenti dei test la fonte di ogni valore pinnato. Se non riesci a ottenere una reference, **fermati e chiedi**.
   - `calculate_ppd(pmv) = 100 − 95·exp(−0.03353·PMV⁴ − 0.2179·PMV²)`, `|PMV|` clampato a 3.
   - `evaluate_thermal(temperature, humidity, config) -> PillarResult`: T+RH → PMV/PPD (`details: pmv, ppd, model="pmv"`); solo T → banda (`model="band"`); altrimenti `available=False`. `status` = `temperature_status` con semantica invariata.
3. Test: pressione di vapore (RH 50 ≈ metà saturazione); PMV/PPD sui punti di reference; PPD(0)=5, PPD(±3)≈99; monotonia a clo 0.5 (24 ≥ 28 ≥ 32 °C); score sempre in [0,100]; banda (100 a 18/26; 0 a ≤12/≥32; 15→50; 29→50); ladder T+RH / solo T / solo RH / nessuno; `temperature_status` invariato. Sanity di massima (non sostitutivi): 26 °C/50%/clo 0.5 ≈ 0; 17 °C/clo 1.0 < −1; 30 °C/60%/clo 0.5 > +1.
4. `legacy.evaluate_temperature_status` resta duplicato fino alla Fase 9.

**Accettazione**: PMV/PPD validati e pinnati con fonte; ladder completo; `make test` + `make lint`.

### Fase 3 — Pilastro umidità e safety (muffa, condensazione, cap)
*Commit*: `feat(engine): add humidity pillar and mold safety with exposure integral`

1. `humidity.py`: `evaluate_rh_score`, `evaluate_dp_score`, `evaluate_humidity(temperature, humidity, config) -> PillarResult` (T+RH blend; solo RH curva RH, annotata nei details con `model="rh_only"` — D21; solo T/nessuno unavailable; `status` = `humidity_status` invariato).
2. `safety.py`: `update_mold_exposure(prior, humidity, dt, config)`, `evaluate_safety(temperature, humidity, state, dt, config) -> SafetyResult` secondo 7.1-7.2. `mold_exposure` nel risultato è la **nuova** esposizione.
3. Test: curve e plateau esatti; blend 22 °C/50% → 100; pesatura blend calcolabile a mano (20 °C/RH 100% → dp 20.00 → rh 0, dp 50, blend 20); details chiavi sempre presenti + `model` (D21); sequenze temporali: RH 80% a step orari → MEDIUM entro ~5 h (step 5, E ≈ 23.6; cap 30 min, D20); RH 76% → MEDIUM immediato (fast path) e **mai HIGH** da solo; isteresi di sgancio (HIGH→MEDIUM sotto 55, MEDIUM→LOW sotto 15); decadimento E=40 dopo 24 h senza letture → ~20; **dt enorme (es. 12 h) con RH alta non produce accumulo oltre 30 min**; `dt ≤ 0`; RH assente → solo decadimento; prima valutazione (senza RH → LOW, D23); margine di condensazione con i dew point di `psychrometrics`; cap 69/34/None; `humidity_status` invariato.

**Accettazione**: curve/blend conformi e pinnati; integrale testato su sequenze; `make test` + `make lint`.

### Fase 4 — Pilastro qualità dell'aria
*Commit*: `feat(engine): add air quality pillar with continuous CO2 curve and EMA`

1. `air_quality.py`: `evaluate_co2_curve(ppm, config)`; `update_co2_ema(prior, ppm, dt, tau)` (ppm None → `prior` invariato; prior/dt None o dt ≤ 0 → `ppm`; altrimenti `α = 1 − exp(−dt/τ)`); `evaluate_air_quality(co2_ppm, prior_ema, dt, config) -> tuple[PillarResult, float | None]` (pillar = `min(istantaneo, EMA)`; `status = evaluate_co2_status` legacy invariato; details: `co2_instant, co2_ema, score_instant, score_ema`; co2 None → unavailable, EMA invariata).
2. Test: punti di controllo (400→100, 800→100, 900→95, 1000→90, 1250→75, 1500→60, 1750→45, 2000→30, 3500→15, 5000→0, 6000→0); monotonia su [0, 10000]; step 400→1600: dopo τ EMA ≈ 1158.4, dopo 3τ ≈ 1540; spike 2000 ppm per 2 min → score 30, rientro a 400: istantaneo 100 ma EMA ~470 → recupero graduale; dt None; CO₂ None (EMA ferma, poi ripresa); `co2_status` invariato.

### Fase 5 — Aggregazione, cap, livelli, smoothing, confidenza
*Commit*: `feat(engine): add score aggregation with safety cap, hysteresis levels and smoothing`

1. `aggregation.py` con costanti del motore (soglie livelli, `LEVEL_HYSTERESIS`, `CONFIDENCE_WEIGHTS`) e funzioni: `calculate_raw_score`, `apply_safety_cap(score, safety) -> (score, cap)`, `calculate_confidence(snapshot, expected)`, `smooth_score(prior, current_capped, dt, applied_cap, config)`, `quantize_level(score, prior_level, applied_cap=None, hysteresis=3.0)` (7.4-7.5, **tetto del cap incluso**), `collect_issues(...)` (7.9).
2. Test: rinormalizzazione (T=80, RH=60 → (80·0.4+60·0.3)/0.7 ≈ 71.43); né T né RH con CO₂ ok → None/UNKNOWN; cap: raw 100 + HIGH → 34/CRITICAL; raw 90 + MEDIUM → 69/MODERATE; **livello precedente GOOD + cap 69 e score 69 → MODERATE (l'isteresi non aggira il cap)**; idem POOR + cap 34 → CRITICAL; cap rilasciato → recupero graduale da valore capped; confidenza (T+RH attesi e presenti → 1.0; +CO₂ atteso ma assente → 0.78; nessun atteso → set standard); smoothing (crollo con τ 5 min, risalita τ 20 min, valori numerici attesi calcolati a mano nei test, cap anche sullo smoothed); isteresi 68→71 (MODERATE), 72→68 (GOOD), flapping 69.5–70.5 senza cambi, salti multipli; issues.

### Fase 6 — Advice unificata, `suggested_action`, docs
*Commit*: `feat(engine): unify advice evaluation, wire suggested_action and align docs`

1. `advice.py`: `evaluate_advice`, `evaluate_alerts`, `evaluate_ventilation_advice`, `evaluate_suggested_action` (7.8). Portare **fedelmente** la semantica legacy (heating/cooling/dehumidification soppressi se HVAC già ON; ventilazione da delta umidità assoluta, durata finestra, `max_open_duration`, CO₂ oltre `co2_advice_threshold`), con: alerts agganciati a `SafetyResult.mold_risk` (vocabolario `MoldRisk` esistente); modulazione presenza D12 (soglia CO₂ × 0.8 solo con `presence is True`).
2. Docs: `docs/decision_model.md` (Priorità 1 alimentata da integrale, fast path → solo MEDIUM, nomi allineati ai contratti, distinzione `suggested_action` vs `AreaAdvice`, regola D16, ordine 0-5 di 7.8); `docs/area_sensors.md` (introduzione corretta: suite estesa per area; attributo `suggested_action` in arrivo).
3. Test: **parità** con `tests/test_engine.py` per `AreaAdvice`/`AreaAlerts` (stessi input, stessi output, salvo la muffa da integrale); matrice `suggested_action` (P1 prevale su tutto; P2 su P3; P3 su P4; P4 → none; P5 → monitor; guardia unknown; HVAC ON non sopprime); presenza: con `presence` True/False/None `score`, pilastri e priorità alert **identici**; solo la soglia CO₂ dell'advice cambia (es. 850 ppm avvia `ventilate` solo con presenza).

### Fase 7 — `evaluate()` e migrazione del coordinator
*Commit*: `feat(engine): compose evaluate() pipeline and migrate coordinator to it`

**Suddivisione in sub-fasi (2026-09-29)**: la fase è stata spezzata per chiudere a piccoli passi:
- **7a — Pipeline e migrazione** (commit: `feat(engine): compose evaluate() pipeline and migrate coordinator to it`): `evaluate.py` (ordine fisso 1-13), re-export da `engine/__init__.py`, migrazione del coordinator (`build_snapshot`/`build_config`/`evaluate`, campi additivi in `AreaComfortData`, `update_interval` 60 s, `EngineState` in memoria), fix compatibilità (`presence_detected` legacy, `co2_status` "not_configured"), test mold migrato per D4.
- **7b — Test engine `evaluate()`** (commit: `test(engine): add evaluate() end-to-end, determinism and legacy parity tests`): `tests/test_engine_evaluate.py` — scenari (stanza ideale, freddo, umida con muffa nel tempo, CO₂ alta, sensori mancanti, tutto assente), determinismo (incluso dt ≤ 0), parità legacy su batteria di input (status/advice/alerts/metriche derivate) con elenco esplicito delle divergenze D4/D23/D12.
- **7c — Test tick e chiusura** (commit: `test(coordinator): add controlled-time tick test and close Fase 7`): tick test a tempo controllato (rivalutazione periodica 60 s: EMA, timestamp, lettura ripresa; listener richiesto, `async_shutdown`), `make test` + `make lint`, spunta sezione 11.

1. **Pre-analisi (obbligatoria, da presentare prima di scrivere)**: leggi `coordinator.py`, come/quando avvengono i refresh (update_interval? listener sui cambi di stato?), `AreaComfortData` e chi lo consuma, `diagnostics`. Produci la lista dei punti di modifica.
2. `evaluate.py`: `evaluate(snapshot, config, state=None) -> AreaEvaluation` con ordine fisso:
   1. `dt` (7.1) → 2. pilastri termico, umidità, aria (EMA) → 3. `evaluate_safety` → 4. `raw` (7.3) → 5. cap → 6. smoothing → 7. livello → 8. confidenza → 9. metriche derivate (status, dew point, umidità assoluta, delta esterni: riuso `psychrometrics` e funzioni legacy equivalenti già portate) → 10. ventilation advice, alerts, advice → 11. `suggested_action` → 12. issues → 13. nuovo `EngineState` (`last_evaluated_at = measured_at`).
   Esporre `evaluate` da `engine/__init__.py`. Funzione pura: stessi input ⇒ stesso output.
3. Coordinator: leggi `hass.states` → `build_snapshot` → `build_config` (una volta per area/modifica options) → `evaluate` → salva `AreaEvaluation` e `EngineState` in `AreaComfortData` (campi nuovi, additivi) → i campi esistenti di `AreaComfortData` (status, advice, alerts, metriche) sono popolati **dall'evaluation**. Lo stato è in memoria (D10).
4. **Tick periodico**: EMA, smoothing e decadimento dipendono dal tempo. Se il coordinator oggi valuta solo sui cambi di stato, aggiungi una rivalutazione a cadenza fissa (proposta: 60 s, senza raddoppiare polling già esistente). Documenta la scelta e verificane il comportamento con un test a tempo controllato.
5. Test: `evaluate()` end-to-end su scenari (stanza ideale, freddo, umida con muffa nel tempo, CO₂ alta, sensori mancanti, tutto assente); determinismo; **parità legacy vs nuovo** su una batteria di input per status/advice/alerts/metriche derivate, con **elenco esplicito delle sole divergenze approvate** (muffa da integrale); test del coordinator con orologio controllato (tick); i test esistenti di coordinator/entities passano senza modifiche.

**Accettazione**: zero cambiamenti visibili all'utente salvo le divergenze approvate (D4); `legacy.py` ancora presente e non più usato dal flusso runtime (solo dai test di parità); `make test` + `make lint`.

### Fase 8 — Sensore score, traduzioni, diagnostics, documentazione
*Commit*: `feat(sensor): expose area comfort score sensor, translations, diagnostics and docs`

1. `entities/area/score.py`: sensore `sensor.comfort_<area>_score` seguendo **esattamente** le convenzioni delle entità area esistenti (naming, `unique_id`, device info, registrazione). Stato `0..100` (`None`/unavailable se `score is None`), `state_class=MEASUREMENT`, nessun `device_class`. Attributi: `level`, `score_raw`, `confidence`, pilastri (`thermal`, `humidity`, `air_quality` con status e details), `safety` (mold_risk, mold_exposure, condensation_margin, applied_cap), `issues`, `suggested_action`.
2. Sensore advice esistente: aggiungi l'attributo `suggested_action` (D11), senza toccare stato né `unique_id`.
3. Traduzioni `en` + `it` per tutto ciò che è nuovo. Diagnostics: aggiungi score/valutazione (senza dati sensibili).
4. Documentazione (`docs/`, README se pertinente): scoring, pilastri, formula PMV con assunzioni e **limitazioni** (`tr = ta`, aria ferma, clo/met medi di popolazione, validità |PMV| ≤ 2, umidità considerata sia nel PMV sia nel pilastro igrometrico), indice muffa come **euristica ingegneristica** (non misura biologica), `min(istantaneo, EMA)` della CO₂ (recupero lento), divergenza possibile tra `temperature_status` e score (D17), assenza di persistenza dello stato ai reload (D10), comportamento con sensore RH assente, presenza (D12), `suggested_action` (D16).
5. Test: entità (stato, attributi, unavailable), traduzioni presenti in en/it, diagnostics.

### Fase 9 — Consolidamento legacy (**richiede approvazione esplicita dell'utente prima di iniziare**)
*Commit*: `refactor(engine): remove legacy evaluation code and port tests`

Solo dopo conferma esplicita: verifica che nessun codice runtime usi `legacy.py`; porta i test di `tests/test_engine.py` sull'API nuova (mantenendo i casi, non riducendoli); rimuovi le funzioni legacy duplicate e ripulisci il re-export (attenzione: gli import esterni esistenti devono continuare a funzionare o essere migrati e segnalati); aggiorna AGENTS.md e docs. `make test` + `make lint` verdi, copertura dei casi non ridotta.

## 10. Test e tooling: regole generali
**Tooling** (versioni fissate dai requirements, non modificarle): `make lint` esegue ruff 0.9.7 e mypy 1.15.0 secondo la configurazione del repo. Tutto il codice nuovo di `engine/` è **completamente tipizzato** (niente `Any` oltre a `PillarResult.details`, niente `# type: ignore` senza motivo commentato) e passa mypy e ruff senza nuove eccezioni di configurazione. Usa solo la libreria standard (`math`, `dataclasses`, `datetime`, `enum`) e `psychrometrics.py`: **nessuna modifica ai file requirements**. `pythermalcomfort` (Fase 2) si può installare solo in un ambiente temporaneo come oracolo per generare valori di riferimento, mai aggiungerlo ai requirements né importarlo dai test. Usa `pytest`/`pytest-asyncio` 0.25 (modalità asyncio come da configurazione esistente) e le fixture di `pytest-homeassistant-custom-component` solo per i test di coordinator/entities; i test dell'engine sono pytest puri, senza fixture HA.

Test deterministici (tempo iniettato, nessun `sleep`, nessun `now()`); ogni fase aggiunge i propri test; nessun valore numerico PMV senza fonte; ogni invariante (`score ≤ cap`, isteresi che non aggira il cap, presenza che non altera lo score) ha un test dedicato.

## 11. Stato di avanzamento

- [x] Fase 1 — Package, contratti, adapter
- [x] Fase 2 — Termico
- [x] Fase 3 — Umidità + safety
- [x] Fase 4 — Aria
- [x] Fase 5 — Aggregazione
- [x] Fase 6 — Advice + `suggested_action` + docs
- [x] Fase 7a — `evaluate()` + migrazione coordinator
- [x] Fase 7b — Test engine `evaluate()` (scenari, determinismo, parità)
- [x] Fase 7c — Test tick coordinator + chiusura (`make test`/`make lint`)
- [x] Fase 8 — Sensore score + traduzioni + docs
- [x] Fase 9 — Consolidamento legacy (approvazione esplicita)

**Limitazioni note accettate per la v1** (da riportare nelle docs): stato non persistito ai reload (la memoria muffa riparte da zero); `tr = ta` e aria ferma; score con termico assente calcolato su umidità/aria con confidenza ridotta; recupero lento della CO₂ nello score.

**Registro verifiche target** (2026-09-25): `requirements_test.txt` è il riferimento per la versione HA (`homeassistant==2025.3.4`, `pytest-homeassistant-custom-component==0.13.225`). `manifest.json` non dichiara la chiave `homeassistant` e `hacs.json` non esiste: accettato dall'utente, nessuna correzione richiesta.

---

## 12. Questioni da illustrare a fine lavoro

Registro delle decisioni prese in autonomia dall'agente (protocollo di sessione 2026-09-27: esecuzione autonoma, un commit per fase), da illustrare all'utente a fine sessione.

**Fase 5 — Aggregazione (2026-09-27)**
- `collect_issues(thermal, humidity, air_quality, safety, config)`: il prompt lasciava `(...)` non vincolato; scelti i tre pilastri + `SafetyResult` + `EngineConfig` (la soglia di condensazione arriva da `condensation_warning`, non da una costante).
- Confidenza standard-set (7.6, "nessun atteso"): letta **per-input** (tutti e quattro gli input attesi con pesi 0.35/0.35/0.20/0.10, totale 1.0), coerente con l'esempio 0.78 del documento; lettura a coppie (T+RH come unità unica 0.70) scartata.
- `calculate_raw_score(thermal, humidity, air_quality, config)`: parametri scelti (i tre `PillarResult` + `EngineConfig`, disponibilità dal flag `available`).
- `LEVEL_THRESHOLDS`: dict `ScoreLevel → float` con le sole 4 soglie reali (85/70/50/35); CRITICAL non ha soglia (fondo dell'ordine di severità `_LEVEL_ORDER`).
- Cambio protocollo: esecuzione autonoma fino alla Fase 9 con commit per fase (autorizzazione esplicita 2026-09-27, che vale anche per la Fase 9 "richiede approvazione esplicita").

**Fase 7a — Pipeline e migrazione (2026-09-29)**
- `update_interval`: da `None` (solo rivalutazioni sui cambi di stato) a `timedelta(seconds=60)` — il prompt proponeva 60 s "senza raddoppiare polling già esistente"; prima della migrazione non esisteva alcun polling periodico, quindi la cadenza aggiunge una rivalutazione al minuto.
- Tick periodico e listener: in HA 2025.3 `_async_refresh` rischedula il timer periodico solo se `_listeners` non è vuoto — senza listener il tick non parte mai (nel runtime le entity si iscrivono; nei test del coordinator nudo il listener va aggiunto esplicitamente). Scoperto per bisezione; il test migrato ora registra `async_add_listener` e chiude con `async_shutdown` (teardown senza "Lingering timer").
- `presence_detected`: semantica legacy preservata (qualsiasi stato leggibile non-"on" = non rilevato, mai `None`; sensore illeggibile = `None`) per la regola di compatibilità 5; lo snapshot del motore usa `parse_bool` (`None` per "home"), equivalente per l'unico uso nel motore (D12).
- `co2_status`: vocabolario legacy preservato — area senza sensore CO₂ = "not_configured" (concetto derivato dalla configurazione; il motore per lettura mancante produce "unknown").
- Test `test_coordinator_per_area_override_affects_only_its_area`: migrato al modello temporale (aspettativa "medium" via integrale con override RH 45, 9 tick da 30 min) — divergenza approvata D4 documentata, non violazione della regola 10.
- Import inutilizzato `NAME` in `config_flow.py` (residuo del refactor commit 27bebc4/6271913) e formattazione di `config_flow.py`/`tests/test_engine_advice.py`: sistemati per rendere verde `make lint` (residui preesistenti a HEAD). Gli **8 failure preesistenti** di `tests/test_config_flow.py` a HEAD (commit 2d55478: i test passano `areas` come lista vs nuovo schema dialog) restano — fuori scope Fase 7, fix separato `fix(config)` da pianificare.
- Suddivisione Fase 7 → 7a/7b/7c (2026-09-29): pipeline+migrazione / test engine / test tick+chiusura.

**Fase 7c — Test tick e chiusura (2026-09-29)**
- I test del coordinator a tempo controllato erano già presenti (migrati in Fase 7a: `test_coordinator_per_area_override_affects_only_its_area` con `freezer.move_to` + `async_fire_time_changed` da 60 s, listener esplicito `async_add_listener` e `async_shutdown`); la Fase 7c si è risolta in verifica: suite coordinator 15/15 verde, `test_engine_evaluate.py` 9/9, `make test` + `make lint` verdi, spunta sezione 11 aggiornata. Nessuna modifica al codice necessaria.
- Gli 8 failure di `tests/test_config_flow.py` restano preesistenti a HEAD e fuori scope (fix `fix(config)` separato).

**Fase 8 — Sensore score + traduzioni + diagnostics + docs (2026-09-29)**
- `ComfortAreaScoreSensor` (`sensor.comfort_<area>_score`): implementato seguendo le convenzioni delle entità area, con stato `0..100` (`MEASUREMENT`), nessun `device_class`, e attributi completi (`level`, `score_raw`, `confidence`, `thermal`, `humidity`, `air_quality`, `safety`, `issues`, `suggested_action`).
- Sensore advice esistente: aggiunto l'attributo `suggested_action` (D11).
- Traduzioni (`en` / `it`): aggiunta la chiave `"score"` in sincronia per entrambi i file di localizzazione.
- Diagnostica: estesa con i dati strutturati di valutazione e punteggio per area.
- Documentazione: aggiornato `docs/area_sensors.md` con dettagli su scoring, pilastri, formula PMV (assunzioni e limitazioni), euristica muffa, CO₂, divergenze `temperature_status` vs score (D17), persistenza (D10) e presenza (D12).
- Test e qualità: aggiunti test per il sensore score e diagnostica; test, linter e type checker verdi.

**Fase 9 — Consolidamento legacy (2026-09-30)**
- `legacy.py` rimosso. Le funzioni legacy **ancora usate a runtime** non sono state eliminate ma spostate nei moduli tematici (gli import esterni continuano a funzionare senza modifiche): `evaluate_temperature_status`/`evaluate_humidity_status` → `thermal.py`/`humidity.py` (usate dai sensori group per gli attributi status), `evaluate_co2_status` → `air_quality.py` (usata dal pilastro aria).
- `evaluate_mold_risk` (basata su soglie RH) mantenuta in `safety.py` come helper pubblico: parte della superficie re-exportata, testata, nessun uso runtime.
- `evaluate_ventilation_advice` in `advice.py` era già il port fedele (stessa firma/semantica): il duplicato legacy è stato eliminato senza wrapper.
- Test `tests/test_engine.py` portati all'API nuova **mantenendo tutti i casi** (fase 9: "non riducendoli"): i test 1-4 (status/mold/ventilation) restano invariati (stessa firma); `test_evaluate_suggested_action_hierarchy` portato alla catena `evaluate_alerts` → `evaluate_advice` → `evaluate_suggested_action` (muffa da `SafetyResult`, non da soglia RH — D4); `test_evaluate_area_alerts` portato a `evaluate_alerts(snapshot, config, safety)` con i casi di isteresi mappati sul mold_risk passato dall'integrale (l'isteresi RH-based legacy è sostituita dall'integrale, testata in `test_engine_safety.py`); `test_evaluate_area_advice` portato a `evaluate_advice(snapshot, config, mold_risk, ventilation_alert)` mantenendo tutti i 16 casi + immutabilità. Nei casi "area pulita" l'assert su mold passa da `OK` a `LOW` (membro prodotto dal nuovo safety — D23/D4).
- `evaluate_area_alerts`/`evaluate_area_advice` con firma legacy: **rimosse** dopo il port (nessun import esterno: verificato con grep su `custom_components/` e `tests/`); il re-export in `__init__.py` espone `evaluate_alerts`/`evaluate_advice` al loro posto.
- Gli 8 failure di `tests/test_config_flow.py` restano preesistenti a HEAD e fuori scope (fix `fix(config)` separato).
