from __future__ import annotations

from ..psychrometrics import calculate_absolute_humidity
from .types import (
    AreaAdvice,
    AreaAlerts,
    AreaSnapshot,
    CoolingAdvice,
    CoolingState,
    DehumidificationAdvice,
    DehumidificationState,
    EngineConfig,
    HeatingAdvice,
    HeatingState,
    Level,
    MoldRisk,
    SafetyResult,
    Ventilation,
    VentilationAdvice,
    WindowAdvice,
    WindowState,
)

# Modulazione presenza della soglia CO2 dell'advice (D12): applicata solo con
# presence is True; None e False usano la soglia piena.
PRESENCE_CO2_FACTOR = 0.8


def evaluate_ventilation_advice(
    int_temp: float,
    int_hum: float,
    ext_temp: float | None,
    ext_hum: float | None,
    tolerance: float = 1.5,
) -> str:
    """Confronto di umidità assoluta interna/esterna (port fedele del legacy)."""
    if ext_temp is None or ext_hum is None:
        return "unknown"
    abs_int = calculate_absolute_humidity(int_temp, int_hum)
    abs_ext = calculate_absolute_humidity(ext_temp, ext_hum)
    if abs_int > (abs_ext + tolerance):
        return "ventilate"
    if abs_ext > (abs_int + tolerance):
        return "avoid"
    return "neutral"


def evaluate_alerts(
    snapshot: AreaSnapshot,
    config: EngineConfig,
    safety: SafetyResult,
) -> AreaAlerts:
    """Alerts dell'area, con la muffa agganciata a SafetyResult.mold_risk (7.8).

    La soglia CO2 degli alert resta quella piena (co2_advice_threshold): la
    modulazione presenza D12 riguarda solo la soglia dell'advice.
    """
    if snapshot.temperature is None:
        temp_level = Level.UNKNOWN
    elif snapshot.temperature < config.min_comfortable_temp:
        temp_level = Level.LOW
    elif snapshot.temperature > config.max_comfortable_temp:
        temp_level = Level.HIGH
    else:
        temp_level = Level.OK

    if snapshot.humidity is None:
        hum_level = Level.UNKNOWN
    elif snapshot.humidity < config.min_comfortable_hum:
        hum_level = Level.LOW
    elif snapshot.humidity > config.max_comfortable_hum:
        hum_level = Level.HIGH
    else:
        hum_level = Level.OK

    if (
        snapshot.temperature is None
        or snapshot.humidity is None
        or snapshot.outdoor.temperature is None
        or snapshot.outdoor.humidity is None
    ):
        vent_level = Ventilation.UNKNOWN
    else:
        abs_int = calculate_absolute_humidity(snapshot.temperature, snapshot.humidity)
        abs_ext = calculate_absolute_humidity(
            snapshot.outdoor.temperature, snapshot.outdoor.humidity
        )
        if (
            abs_int > (abs_ext + config.vent_tolerance)
            and snapshot.humidity > config.vent_min_hum
        ):
            if safety.mold_risk == MoldRisk.HIGH:
                vent_level = Ventilation.REQUIRED
            else:
                vent_level = Ventilation.RECOMMENDED
        else:
            vent_level = Ventilation.OK

    if snapshot.co2_ppm is None:
        co2_level = Level.UNKNOWN
    elif snapshot.co2_ppm > config.co2_advice_threshold:
        co2_level = Level.HIGH
    else:
        co2_level = Level.OK

    return AreaAlerts(
        temperature=temp_level,
        humidity=hum_level,
        mold_risk=safety.mold_risk,
        ventilation=vent_level,
        co2=co2_level,
    )


def evaluate_advice(
    snapshot: AreaSnapshot,
    config: EngineConfig,
    mold_risk: MoldRisk,
    ventilation_alert: Ventilation,
) -> AreaAdvice:
    """Advice unificata dell'area (7.8): semantica legacy, muffa da integrale.

    Soppressione HVAC (heating/cooling/dehumidification OK se già ON), CO₂
    oltre soglia → VENTILATE con soglia modulata dalla presenza (D12), finestra
    duration-based e indipendente dalla valutazione di ventilazione.
    """
    if snapshot.temperature is None:
        heating = HeatingAdvice.UNKNOWN
    elif snapshot.temperature < config.min_comfortable_temp:
        if snapshot.heating == HeatingState.ON:
            heating = HeatingAdvice.OK
        else:
            heating = HeatingAdvice.HEATING
    else:
        heating = HeatingAdvice.OK

    if snapshot.temperature is None:
        cooling = CoolingAdvice.UNKNOWN
    elif snapshot.temperature > config.max_comfortable_temp:
        if snapshot.cooling == CoolingState.ON:
            cooling = CoolingAdvice.OK
        else:
            cooling = CoolingAdvice.COOLING
    else:
        cooling = CoolingAdvice.OK

    if snapshot.humidity is None:
        dehumidification = DehumidificationAdvice.UNKNOWN
    elif snapshot.humidity > config.max_comfortable_hum or mold_risk in (
        MoldRisk.MEDIUM,
        MoldRisk.HIGH,
    ):
        if snapshot.dehumidification == DehumidificationState.ON:
            dehumidification = DehumidificationAdvice.OK
        else:
            dehumidification = DehumidificationAdvice.DEHUMIDIFICATION
    else:
        dehumidification = DehumidificationAdvice.OK

    vent_enum = ventilation_alert
    threshold = config.co2_advice_threshold
    if snapshot.presence is True:
        threshold *= PRESENCE_CO2_FACTOR
    if snapshot.co2_ppm is not None and snapshot.co2_ppm > threshold:
        vent_enum = Ventilation.RECOMMENDED

    if vent_enum == Ventilation.UNKNOWN:
        ventilation_advice = VentilationAdvice.UNKNOWN
    elif vent_enum in (Ventilation.RECOMMENDED, Ventilation.REQUIRED):
        ventilation_advice = VentilationAdvice.VENTILATE
    else:
        ventilation_advice = VentilationAdvice.OK

    # La finestra è duration-based e indipendente dalla ventilazione: una
    # finestra aperta troppo a lungo va chiusa anche quando la ventilazione
    # non è valutabile (es. nessun sensore di umidità). Solo il consiglio
    # "apri la finestra" richiede la ventilazione nota.
    if vent_enum in (Ventilation.RECOMMENDED, Ventilation.REQUIRED):
        if snapshot.window_state == WindowState.CLOSED:
            window_advice = WindowAdvice.OPEN
        elif (
            snapshot.window_state == WindowState.OPEN
            and snapshot.window_open_for is not None
        ):
            window_advice = WindowAdvice.OK
        else:
            window_advice = WindowAdvice.UNKNOWN
    elif snapshot.window_state == WindowState.OPEN:
        if snapshot.window_open_for is None:
            window_advice = WindowAdvice.UNKNOWN
        elif snapshot.window_open_for > config.max_open_duration:
            window_advice = WindowAdvice.CLOSE
        else:
            window_advice = WindowAdvice.OK
    else:
        window_advice = WindowAdvice.OK

    return AreaAdvice(
        window_advice=window_advice,
        heating=heating,
        cooling=cooling,
        dehumidification=dehumidification,
        ventilation=ventilation_advice,
    )


def evaluate_suggested_action(
    snapshot: AreaSnapshot,
    config: EngineConfig,
    safety: SafetyResult,
    advice: AreaAdvice,
) -> str:
    """Azione suggerita prioritaria (7.8), pura, ordine di valutazione 0-5.

    Nessuna soppressione HVAC qui (D16): il legacy evaluate_suggested_action
    (mai cablato) serve solo come riferimento.
    """
    temp = snapshot.temperature
    hum = snapshot.humidity

    if temp is None and hum is None:
        return "unknown"

    if safety.mold_risk == MoldRisk.HIGH:
        return "dehumidify_or_heat"

    if temp is not None:
        if temp < config.min_critical_temp:
            return "heating"
        if temp > config.max_critical_temp:
            return "cooling"

    if advice.ventilation == VentilationAdvice.VENTILATE:
        return "ventilate"

    if (
        temp is not None
        and hum is not None
        and config.min_comfortable_temp <= temp <= config.max_comfortable_temp
        and config.min_comfortable_hum <= hum <= config.max_comfortable_hum
        and safety.mold_risk == MoldRisk.LOW
    ):
        return "none"

    return "monitor"
