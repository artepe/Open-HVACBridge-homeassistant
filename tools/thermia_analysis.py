"""Thermia service calculations with explicit atmospheric pressure and evidence."""
import math


def analyze(samples, atmospheric_bar=None):
    points = {
        row["name"]: row["value"] for row in samples
        if row["quality"] == "response_received" and row["value"] is not None
    }
    derived = {}
    for name, a, b in (
        ("condenser_delta_K", "condenser_out", "condenser_in"),
        ("brine_delta_K", "brine_in", "brine_out"),
        ("superheat_K", "suction_temperature", "low_side_dew_point"),
        ("subcooling_K", "high_side_bubble_point", "liquid_line_temperature"),
        ("condenser_approach_K", "high_side_bubble_point", "condenser_out"),
        ("evaporator_approach_K", "brine_out", "low_side_dew_point"),
    ):
        if a in points and b in points:
            derived[name] = points[a] - points[b]
    low = points.get("low_pressure_gauge")
    high = points.get("high_pressure_gauge")
    if atmospheric_bar is not None and low is not None and high is not None:
        if math.isfinite(atmospheric_bar) and atmospheric_bar > 0 and high >= low > -atmospheric_bar:
            derived["absolute_pressure_ratio"] = (high + atmospheric_bar) / (low + atmospheric_bar)
    checks = {
        "phase_alarm": "Kirjaa syöttöjännitteet ja vaihevalvonnan tapahtumat.",
        "inverter_alarm": "Vertaa invertterin omaa vikakoodia ohjaimen hälytysaikaan.",
        "inverter_communication_alarm": "Vertaa paikallista hälytystä Ethernet-vasteisiin ja invertterin lokiin.",
        "high_discharge_alarm": "Vertaa kuumakaasun lämpötilaa ja valmistajan käyttörajoja.",
        "low_superheat_alarm": "Vertaa tulistusta paineeseen ja paisuntaventtiilin asentoon.",
        "pressure_ratio_alarm": "Tarkista paineanturien arvot ja käyttötila.",
    }
    findings = [
        {"signal": name, "severity": "alarm", "value": points[name],
         "confidence": "controller_signal_only", "service_action": action}
        for name, action in checks.items() if points.get(name) == 1
    ]
    assessed = sum(points.get(name) in (0, 1) for name in checks)
    return {
        "derived": derived, "findings": findings,
        "alarm_score_percent": 100 * (assessed - len(findings)) / assessed if assessed else None,
        "alarm_coverage": {"available": assessed, "defined": len(checks)},
    }


def refrigerant_states(samples, atmospheric_bar):
    """Estimate a four-state cycle using paired pressure and temperature readings."""
    from CoolProp.CoolProp import PropsSI

    evidence = {r["name"]: r["value"] for r in samples if r["quality"] == "response_received"}
    required = ("compressor_rpm", "low_pressure_gauge", "high_pressure_gauge",
                "suction_temperature", "discharge_temperature", "liquid_line_temperature")
    if any(evidence.get(name) is None for name in required) or evidence["compressor_rpm"] <= 0:
        return None
    low = (evidence["low_pressure_gauge"] + atmospheric_bar) * 100000
    high = (evidence["high_pressure_gauge"] + atmospheric_bar) * 100000
    if not 0 < low < high or not atmospheric_bar > 0:
        return None
    fluid = "R410A"
    try:
        def prop(output, pressure, temp):
            return PropsSI(output, "P", pressure, "T", temp + 273.15, fluid)

        h1 = prop("H", low, evidence["suction_temperature"])
        h2 = prop("H", high, evidence["discharge_temperature"])
        h3 = prop("H", high, evidence["liquid_line_temperature"])
        entropy = prop("S", low, evidence["suction_temperature"])
        h2s = PropsSI("H", "P", high, "S", entropy, fluid)
    except ValueError:
        return None
    if not h2 > h1 > h3:
        return None
    efficiency = (h2s - h1) / (h2 - h1)
    return {
        "quality": "estimated_cycle",
        "log_ph_states": [
            {"pressure_bar_abs": pressure / 100000, "enthalpy_kJ_kg": enthalpy / 1000}
            for pressure, enthalpy in ((low, h1), (high, h2), (high, h3), (low, h3))
        ],
        "isentropic_efficiency": efficiency if 0 < efficiency <= 1 else None,
        "refrigerant_heating_cop": (h2 - h3) / (h2 - h1),
    }
