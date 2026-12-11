"""Restrict the established EH-800 service-port driver to measurements."""
from .eh800 import OumanUSB

NAMES = {
    1: "L1 calculated supply target", 7: "L1 calculated supply target 2",
    9: "L1 supply water temperature", 10: "Outdoor temperature",
    11: "Outdoor temperature adjusted", 15: "L1 valve calculated position",
    16: "L1 valve position", 21: "Delayed outdoor temperature", 28: "Digital input",
}


class EH800ReadOnly(OumanUSB):
    def _command(self, command, *args, **kwargs):
        if command != 'MEASUREMENTS':
            raise ValueError('EH-800 USB hyväksyy tässä ajurissa vain mittauspyynnön')
        return super()._command(command, *args, **kwargs)


def open_measurements(selection):
    from serial.tools.list_ports import comports

    ports = [p.device for p in comports() if (p.vid, p.pid) == (0xEB03, 0x0920)
             and p.device.startswith('/dev/cu.usbmodem')]
    if selection:
        ports = [p for p in ports if p == selection]
    if len(ports) != 1:
        raise ValueError('Tarvitaan yksi EH-800 USB CDC -laite (EB03:0920)')
    return EH800ReadOnly(ports[0])
