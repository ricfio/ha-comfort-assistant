# Roadmap & Task Tracker (Comfort Assistant Integration)

This document outlines recommended tasks and future improvements.

---

## BACKLOG


### 🔴 High Priority BACKLOG

---

### 🟡 Medium Priority BACKLOG

- [ ] STATE-COLORS: Change sensor colors according its states, e.g. temperature is red if too hot.
- [ ] DERIV-TRENDS: Calcolare la derivata delle tre rilevazioni ambientali: temperatura, umiditá, co2, per osservare le variazioni cioé l'andamento dell'ultima finestra temporale

---

### 🟢 Low Priority BACKLOG

- [ ] DEVICE-NAMES: Valutare nomi device localizzati o con il nome del raggruppamento (es. "Casa — Indoor Comfort"). Oggi i nomi device ("Indoor Comfort", "Outdoor Comfort", "Area X Comfort") sono stringhe letterali inglesi in `device_info`, non traducibili.

---

## Appendix

### DERIV-TRENDS: Derivatives & Trends

**Utilità**: utile sia per l'utente sia per l'engine. Il rate of change di temperatura, umidità e CO₂ permette di rilevare non solo lo stato attuale, ma anche la sua evoluzione (es. CO₂ in rapida crescita → ventilare prima del superamento della soglia; temperatura in rapida diminuzione → possibile finestra aperta).

Home Assistant offre già `derivative` e `trend`, ma Comfort Assistant non dovrebbe dipenderne: il trend è parte del modello decisionale e deve quindi essere disponibile internamente all'engine.

**Implementazione**: il coordinator manterrà un buffer temporale limitato per area/metrica e calcolerà la pendenza tramite regressione lineare sulla finestra temporale, evitando la semplice differenza tra gli ultimi due campioni. La finestra dovrà essere configurabile per metrica, con valori predefiniti sensati.

Il calcolo dovrà gestire campionamento irregolare, dati insufficienti dopo il riavvio e sensori opzionali (es. CO₂ assente in alcune aree).

Il risultato interno dovrà fornire almeno:

- `slope`: variazione normalizzata per ora;
- `direction`: `rising`, `falling`, `stable`;
- affidabilità/dati sufficienti per determinare se il trend è utilizzabile.

**Esposizione HA**: gli stessi dati potranno essere esposti opzionalmente come sensori informativi (`temperature_trend`, `humidity_trend`, `co2_trend`), ma le entità HA saranno una proiezione del modello interno e non la fonte utilizzata dall'engine.

**Engine**: il trend sarà un input complementare a valore corrente, soglie e durata dell'esposizione, permettendo advice/alert predittivi.

**Conclusione**: implementare una singola pipeline interna di trend analysis, riutilizzata sia dall'engine sia dalle eventuali entità HA. Non utilizzare direttamente le piattaforme native `derivative`/`trend` come dipendenza dell'integrazione.
