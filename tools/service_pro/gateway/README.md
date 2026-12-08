# Raksense Gateway collector · Research

The collector shares the Service Pro read adapters and session persistence. It is designed to run on Raspberry Pi OS Lite or Debian using a dedicated service account and a Python environment containing pyserial and websockets. It accepts TCP, RTU, Thermia, NIBE S-series and Mango configurations that the desktop connection interface already validates. It has no listener and uses no NIBE EMMY service-console commands. The service unit restarts failures, the collector backs off after a disconnected session and `heartbeat.json` distinguishes a running process from a fresh measurement. The workbench alarm evaluator operates while good samples are received.

Install the source tree under the location in the service unit. Install a site configuration with mode 0600, owned by the service account. Use one deployment, SQLite directory and configuration per site. The top-level object contains a `connection` object with the desktop fields and optional `ha_token` for the WebSocket reader. Configure Modbus authorization and the approved physical target locally. For example, a test fixture can use Modbus TCP to a documentation address:

```json
{"connection":{"mode":"tcp","host":"192.0.2.10","port":502,"unit":1,"fc":4,"address":0,"count":1,"interval":10,"authorized":true}}
```

The desktop Buildings view stores approved per-site Mirror endpoints and loads them into the local connection form. No network connection is initiated by selecting a site. Deploy any Mirror behind an approved private-site route or Tailnet ACL, with per-site authorization; never publish Modbus ports. A central ingestion contract, authenticated uplink, MQTT delivery/spooling and managed Tailscale provisioning remain future work. This collector does not install or configure them.
