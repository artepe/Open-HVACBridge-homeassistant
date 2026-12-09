"""Transport-neutral Thermia export. Binding requires the actual Gateway contract."""


def gateway_sample(snapshot):
    """Return Open HVAC telemetry for mapping once the Gateway schema is supplied."""
    return {
        "schema": "openhvac.thermia.v1",
        "site": snapshot["site"],
        "device": snapshot["device"],
        "observed_at": snapshot["time"],
        "available": snapshot["online"],
        "register_profile": snapshot["profile"],
        "signals": snapshot["registers"],
        "derived": snapshot["derived"],
        "diagnostics": {"error": snapshot["error"], "requests": snapshot["requests"]},
    }
