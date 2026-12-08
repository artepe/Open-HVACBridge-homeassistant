"""Use the repository's existing offline CoolProp calculator."""
import importlib.util
from pathlib import Path


def state_points(request):
    if request.get('confirmed') is not True:
        raise ValueError('Vahvista kylmäaine ja samanaikaiset mittaukset oikeista mittauspisteistä')
    root=Path(__file__).parent
    calculator=root/'tools'/'refrigerant_state_calculator.py'
    if not calculator.is_file():
        calculator=root.parent/'refrigerant_state_calculator.py'
    spec=importlib.util.spec_from_file_location('refrigerant_state_calculator',calculator)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    points=('suction','discharge','liquid')
    arguments=[request.get('fluid')]
    for point in points:
        arguments.extend((request.get(point+'_pressure'),request.get(point+'_temperature')))
    result=module.calculate(*arguments)
    enthalpies=['enthalpy_suction_kj_kg','enthalpy_discharge_kj_kg','enthalpy_condenser_out_kj_kg']
    result['points']=[dict(name=point,pressure=float(request[point+'_pressure']),enthalpy=result[key])
                      for point,key in zip(points,enthalpies)]
    return result
