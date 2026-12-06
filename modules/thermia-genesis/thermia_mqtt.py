"""Publish Thermia telemetry and Home Assistant MQTT discovery."""
import argparse
import json
import logging
import os
import re
from threading import Event

from thermia_diagnostics import History, monitor_keys, poll
from thermia_driver import MAPS, ThermiaDriver


def discovery_messages(driver, keys, discovery_prefix="homeassistant", expire_after=45):
    for identifier in (driver.site, driver.device):
        if not re.fullmatch(r"[a-zA-Z0-9._-]+", identifier):
            raise ValueError("Site and device must use letters, numbers, dot, underscore or hyphen")
    identity = f"{len(driver.site)}_{driver.site}_{driver.device}"
    base = f"openhvac/thermia/{driver.site}/{driver.device}"
    mode = {"°C": "temperature", "%": None, "W": "power", "s": "duration"}
    for row in driver.profile["registers"]:
        key, unit = row["key"], row["unit"]
        if key not in keys:
            continue
        binary = row["type"] == "bool"
        component = "binary_sensor" if binary else "sensor"
        config = {
            "name": row["label"], "unique_id": f"thermia_{identity}_{key}",
            "state_topic": base + "/state",
            "expire_after": expire_after,
            "value_template": "{{ value_json.registers.get('" + key + "', {}).get('value', none) }}",
            "availability_mode": "all",
            "availability": [
                {"topic": base + "/bridge"},
                {"topic": base + "/state", "value_template":
                 "{{ 'online' if value_json.online and value_json.registers.get('" + key + "', {}).get('value') is not none else 'offline' }}"},
            ],
            "device": {"identifiers": [f"thermia_{identity}"], "manufacturer": "Thermia",
                       "name": f"Thermia {driver.site}/{driver.device}"},
        }
        if binary:
            config.update(payload_on="1.0", payload_off="0.0")
            if key in {"a", "b", "c", "mix_alarm", "mix_sensor", "inverter_alarm", "hp_alarm", "lp_alarm",
                       "dhw_mid_alarm", "dhw_top_alarm", "external_alarm"}:
                config["device_class"] = "problem"
        elif unit:
            config["unit_of_measurement"] = unit
            if mode.get(unit):
                config["device_class"] = mode[unit]
        yield f"{discovery_prefix}/{component}/thermia_{identity}/{key}/config", config


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--broker", required=True)
    parser.add_argument("--broker-port", type=int)
    parser.add_argument("--tls", action="store_true")
    parser.add_argument("--host", default="192.0.2.107")
    parser.add_argument("--port", type=int, default=502)
    parser.add_argument("--unit", type=int, default=1)
    parser.add_argument("--site", default="local")
    parser.add_argument("--device", default="mega-s")
    parser.add_argument("--profile", default="genesis-9-candidate", choices=MAPS)
    parser.add_argument("--interval", type=float, default=15)
    parser.add_argument("--full", action="store_true", help="Poll all candidates at intervals of at least 30 seconds")
    parser.add_argument("--history")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        import paho.mqtt.client as mqtt

        driver = ThermiaDriver(args.host, args.port, args.unit, site=args.site, device=args.device, profile=args.profile)
        keys = monitor_keys(driver) | {"mix_alarm", "start_ok", "start_timer", "demands"}
        if args.full:
            keys = {r["key"] for r in driver.profile["registers"]}
        interval = max(30 if args.full else 15, args.interval)
        messages = list(discovery_messages(driver, keys, expire_after=max(45, int(interval * 3))))
        history = History(args.history)
        base = f"openhvac/thermia/{args.site}/{args.device}"

        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        username = os.environ.get("THERMIA_MQTT_USERNAME")
        if username:
            client.username_pw_set(username, os.environ.get("THERMIA_MQTT_PASSWORD"))
        if args.tls:
            client.tls_set()
        client.will_set(base + "/bridge", "offline", qos=1, retain=True)
        client.reconnect_delay_set(min_delay=1, max_delay=30)

        def connected(client, userdata, flags, reason_code, properties):
            if reason_code.is_failure:
                logging.error("MQTT connection rejected: %s", reason_code)
                return
            # Clear previous measurements before signalling the bridge is live.
            client.publish(base + "/state", '{"online":false,"registers":{}}', qos=1, retain=True)
            for topic, config in messages:
                client.publish(topic, json.dumps(config, ensure_ascii=False), qos=1, retain=True)
            client.publish(base + "/bridge", "online", qos=1, retain=True)

        client.on_connect = connected
        client.connect_async(args.broker, args.broker_port or (8883 if args.tls else 1883))
        client.loop_start()

        def publish(result):
            history.add(result)
            if client.is_connected():
                message = client.publish(base + "/state", json.dumps(result, ensure_ascii=False), qos=1, retain=True)
                if message.rc != mqtt.MQTT_ERR_SUCCESS:
                    logging.warning("MQTT publish result: %s", message.rc)

        try:
            poll(driver, keys, Event(), publish, interval=interval)
        finally:
            if client.is_connected():
                message = client.publish(base + "/bridge", "offline", qos=1, retain=True)
                try:
                    message.wait_for_publish(timeout=2)
                except RuntimeError as exc:
                    logging.warning("MQTT offline publish: %s", exc)
            client.disconnect()
            client.loop_stop()
        return 0
    except KeyboardInterrupt:
        return 0
    except (ImportError, OSError, ValueError) as exc:
        logging.error("%s", exc)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
