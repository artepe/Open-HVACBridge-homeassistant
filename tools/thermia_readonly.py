#!/usr/bin/env python3
"""Read-only Thermia Genesis Modbus TCP diagnostics; standard library only."""
import argparse
import csv
import datetime
import socket
import struct
import sys
import time

# Genesis Mega/Mega Eco 14.00, zero-based addresses.
# scale=0 means an unsigned 32-bit counter, high word first.
# Signed conversion only on documented physical signed quantities.
POINTS = [
    (4,5,"compressor_rpm",1,False,"rpm"),
    (4,7,"discharge_temperature",100,True,"C"),
    (4,8,"condenser_in",100,True,"C"),
    (4,9,"condenser_out",100,True,"C"),
    (4,10,"brine_in",100,True,"C"),
    (4,11,"brine_out",100,True,"C"),
    (4,39,"condenser_pump",100,False,"%"),
    (4,44,"brine_pump",100,False,"%"),
    (4,48,"compressor_hours",0,False,"h"),
    (4,50,"hot_water_hours",0,False,"h"),
    (4,52,"external_heater_hours",0,False,"h"),
    (4,57,"software_major",1,False,""),
    (4,58,"software_minor",1,False,""),
    (4,59,"software_micro",1,False,""),
    (4,60,"start_block_timer",1,False,"s"),
    (4,61,"current_gear",100,False,""),
    (4,122,"high_side_bubble_point",100,True,"C"),
    (4,123,"high_side_dew_point",100,True,"C"),
    (4,124,"low_side_dew_point",100,True,"C"),
    (4,125,"superheat",100,True,"K"),
    (4,126,"subcooling",100,True,"K"),
    (4,127,"low_pressure_gauge",100,True,"bar(g)"),
    (4,128,"high_pressure_gauge",100,True,"bar(g)"),
    (4,129,"liquid_line_temperature",100,True,"C"),
    (4,130,"suction_temperature",100,True,"C"),
    (4,131,"heating_integral",1,True,""),
    (4,132,"gear_p",100,True,""),
    (4,133,"gear_i",100,True,""),
    (4,134,"gear_d",100,True,""),
    (4,139,"hot_water_desired_gear",1,False,""),
    (4,140,"heating_desired_gear",1,False,""),
    (4,143,"available_genesis_secondaries",1,False,""),
    (4,145,"distributed_gears",1,False,""),
    (4,152,"hot_gas_end_tank_disconnected",1,False,""),
    (4,311,"control_major",1,False,""),
    (4,312,"control_minor",1,False,""),
    (4,313,"control_micro",1,False,""),
    (4,315,"expansion_valve",100,False,"%"),
    (4,319,"inverter_temperature",1,True,"C"),
    (2,9,"high_pressure_alarm",1,False,""),
    (2,10,"low_pressure_alarm",1,False,""),
    (2,11,"high_discharge_alarm",1,False,""),
    (2,12,"pressure_limit_indication",1,False,""),
    (2,22,"phase_alarm",1,False,""),
    (2,23,"inverter_alarm",1,False,""),
    (2,25,"low_compressor_speed_alarm",1,False,""),
    (2,26,"low_superheat_alarm",1,False,""),
    (2,27,"pressure_ratio_alarm",1,False,""),
    (2,28,"compressor_envelope_alarm",1,False,""),
    (2,66,"sum_alarm",1,False,""),
    (2,75,"inverter_communication_alarm",1,False,""),
    (2,86,"oil_boost",1,False,""),
    (2,199,"compressor_command",1,False,""),
    (2,206,"external_heater_command",1,False,""),
    (2,213,"hot_gas_pump_command",1,False,""),
    (2,218,"brine_pump_command",1,False,""),
    (2,221,"external_heater_active",1,False,""),
    (2,224,"heat_pump_stopping",1,False,""),
    (2,225,"start_permitted",1,False,""),
    (2,246,"compressor_cannot_speed_up",1,False,""),
    (1,14,"hot_gas_pump_enabled",1,False,""),
    (3,71,"hot_gas_start_temperature",100,True,"C"),
    (3,72,"hot_gas_lower_stop_temperature",100,True,"C"),
    (3,73,"hot_gas_upper_stop_temperature",100,True,"C"),
]
class ModbusException(Exception):
    pass

def read_exact(sock, n):
    data = b""
    while len(data) < n:
        part = sock.recv(n - len(data))
        if not part:
            raise ConnectionError("peer closed connection")
        data += part
    return data

def read(sock, unit, tid, fc, addr, count=1):
    if fc not in (1,2,3,4) or not 1 <= count <= 16 or not 0 <= addr <= 65536-count:
        raise ValueError("read-only function and bounded count required")
    sock.sendall(struct.pack(">HHHBBHH", tid, 0, 6, unit, fc, addr, count))
    tx, proto, length, uid = struct.unpack(">HHHB",read_exact(sock,7))
    if (tx,proto,uid) != (tid,0,unit) or not 3 <= length <= 254:
        raise ConnectionError("invalid MBAP header")
    pdu = read_exact(sock,length-1)
    if pdu[0] == (fc | 128) and len(pdu) == 2:
        raise ModbusException(f"exception {pdu[1]}")
    n = (count+7)//8 if fc in (1,2) else count*2
    if len(pdu) != n+2 or pdu[0] != fc or pdu[1] != n:
        raise ConnectionError("invalid Modbus response")
    if fc in (1,2):
        return [(pdu[2+i//8] >> (i%8)) & 1 for i in range(count)]
    return list(struct.unpack(">"+"H"*count,pdu[2:]))

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("host")
    p.add_argument("--port",type=int,default=502)
    p.add_argument("--unit",type=int,default=1)
    p.add_argument("--interval",type=float,default=0,help="0=one snapshot; otherwise seconds between snapshots, minimum 5")
    p.add_argument("--group",choices=["all","inverter","hgw"],default="all")
    a = p.parse_args()
    if not 0 <= a.unit <= 247 or (a.interval != 0 and a.interval < 5):
        p.error("invalid unit or interval")
    points = POINTS if a.group == "all" else [
        q for q in POINTS if (q[2] in {
            "compressor_rpm","discharge_temperature","inverter_temperature",
            "phase_alarm","inverter_alarm","inverter_communication_alarm",
            "sum_alarm","compressor_command","compressor_cannot_speed_up",
            "oil_boost","start_permitted"} if a.group == "inverter" else
            q[2].startswith("hot_gas") or q[2] in {"external_heater_hours","hot_water_hours","external_heater_active"})]
    out = csv.writer(sys.stdout)
    out.writerow(["time_utc","fc","address","name","raw","value","unit","status"])
    tid = 0
    try:
        with socket.create_connection((a.host,a.port),timeout=3) as sock:
            while True:
                for fc,addr,name,scale,signed,unit in points:
                    tid = (tid+1)%65536
                    stamp = datetime.datetime.now(datetime.timezone.utc).isoformat()
                    try:
                        raw = read(sock,a.unit,tid,fc,addr,2 if scale==0 else 1)
                        if scale==0:
                            value = raw[0]*65536+raw[1]
                        else:
                            value = raw[0] - 65536 if signed and raw[0]>=32768 else raw[0]
                            value /= scale
                        out.writerow([stamp,fc,addr,name,":".join(f"{r:04x}" for r in raw),value,unit,"response_received"])
                    except ModbusException as e:
                        out.writerow([stamp,fc,addr,name,"","",unit,str(e)])
                    sys.stdout.flush()
                    time.sleep(0.2)
                if not a.interval:
                    break
                time.sleep(a.interval)
    except KeyboardInterrupt:
        return 0
    except (OSError,ConnectionError) as e:
        print(f"Stopped on connection error: {e}",file=sys.stderr)
        return 1
    return 0

if __name__ == "__main__":
    sys.exit(main())
