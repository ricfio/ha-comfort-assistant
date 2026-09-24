Riscrivi/refactora completamente la gestione Config Flow / Options Flow della mia integrazione Home Assistant "Comfort Assistant".

Obiettivo: architettura pulita e conforme alle best practice HA moderne.

Regole:
- `config_flow.py` = configurazione strutturale:
  - nome/title
  - sensori outdoor
  - aree
  - sensori associati alle aree
- `options_flow.py` = impostazioni modificabili:
  - thresholds
  - overrides per area
- Non duplicare logica tra i due flow.
- Usa `self.config_entry.data` per la configurazione strutturale.
- Usa `self.config_entry.options` per thresholds/overrides.
- Usa `OptionsFlowWithReload` se appropriato.
- Mantieni compatibilità con HA moderno.
- Elimina codice obsoleto, duplicato e workaround.
- Non mantenere il vecchio approccio `_data` unico per ConfigFlow e OptionsFlow.
- Evita mappe separate tipo `_area_window_map`, `_area_heating_map`, ecc.: usa una struttura per-area.
- Mantieni l'ordine delle aree configurate.
- Gestisci correttamente il caso senza aree.
- Non perdere valori già configurati durante Options Flow.
- Gli overrides devono poter essere modificati senza cancellare quelli delle altre aree.
- Non introdurre complessità inutile.

Struttura desiderata:

config_entry.data:
  outdoor:
    weather
    temperature
    humidity
  internal:
    areas:
      - area_id
        temperature_sensor
        humidity_sensor
        co2_sensor
        presence_sensor
        window_sensor
        heating_sensor
        cooling_sensor
        dehumidification_sensor

config_entry.options:
  thresholds:
    temperature
    humidity
    ventilation
    window
  overrides:
    <area_id>:
      temperature: ...
      humidity: ...

Inoltre adatta il coordinator affinché legga:
- configurazione strutturale da `config_entry.data`
- thresholds/overrides da `config_entry.options`

Se necessario aggiungi in `const.py` le costanti mancanti, evitando stringhe hardcoded.

Output:
1. `config_flow.py` completo
2. `options_flow.py` completo
3. solo le modifiche necessarie al coordinator
4. eventuali modifiche necessarie a `__init__.py` / `const.py`
5. nessuna spiegazione prolissa: per ogni modifica indica brevemente il motivo.

Parti dal codice che ti fornisco e non inventare API o strutture non necessarie.
