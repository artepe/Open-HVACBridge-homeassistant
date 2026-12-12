import json
import unittest
from ouman_eh203.metadata import PARAMETERS, get_metadata
from ouman_eh203.registry import FIELDS

class MetadataIntegrityTests(unittest.TestCase):
    def test_schema(self):
        for key, row in PARAMETERS.items():
            with self.subTest(key=key):
                self.assertEqual(row['key'],key)
                for name in ('label','lcd_label','description','menu_path','manual_page'):
                    self.assertEqual(set(row[name]),{'fi','en'})
                for page in row['manual_page'].values():
                    self.assertTrue(page is None or type(page) is int and 1 <= page <= 48)
                self.assertIn(row['access_level'],(None,'user','service','special_service'))
                json.dumps(row,allow_nan=False)

    def test_dependency_references(self):
        for key,row in PARAMETERS.items():
            deps=row['dependencies'] or {}
            for name in ('curve_type_key','motor_type_key','shared_with','delay_key','used_by','automatic_limit_increase'):
                if name in deps:
                    self.assertIn(deps[name],PARAMETERS)
                    self.assertNotEqual(deps[name],key)
            if 'visible_values' in deps:
                self.assertLessEqual(set(deps['visible_values']),set(PARAMETERS[deps['curve_type_key']]['choices']))
            if 'shared_with' in deps:
                self.assertEqual(PARAMETERS[deps['shared_with']]['dependencies']['shared_with'],key)

    def test_enum_defaults(self):
        for key,row in PARAMETERS.items():
            if 'choices' in row:
                if row['factory_default'] is not None:
                    self.assertIn(row['factory_default'],row['choices'])
                for choice in row['choices'].values():
                    self.assertEqual(set(choice),{'fi','en'})

    def test_pump_mapping_does_not_authorize_restore_or_invent_defaults(self):
        self.assertNotIn('valve_center_close', PARAMETERS)
        for key in ('pump_summer_threshold','l1_summer_valve_close','l2_summer_valve_close'):
            row=get_metadata(key)
            self.assertEqual(row['documentation_status'],'partial')
            self.assertIsNone(row['factory_default'])
            self.assertEqual(row['dependencies']['r1_config'],5)
            self.assertEqual(row['write_policy'],'restore_validator_only')
        self.assertIsNone(get_metadata('pump_summer_threshold')['manual_range'])
        self.assertEqual(get_metadata('l1_summer_valve_close')['manual_range'],[0,1])
        self.assertIsNone(get_metadata('r1_config')['factory_default'])
        self.assertEqual(set(get_metadata('r1_config')['choices']),{0,1,4,5,6,7,8})


    def test_r2_modes_and_subtype_dependencies(self):
        self.assertEqual(set(get_metadata('r2_config')['choices']),{0,1,3,4,8})
        self.assertEqual(set(get_metadata('r2_pump_type')['choices']),{0,1,2})
        self.assertEqual(get_metadata('r2_pump_type')['dependencies'],{'r2_config':3})
        self.assertEqual(get_metadata('r1_config')['choices'][8]['fi'],'Poltinohjaus')
        self.assertEqual(get_metadata('r2_config')['choices'][8]['fi'],'Sähkövastuksen ohjaus')
        for key in ('r2_pump_type','r2_heater_threshold','r2_heater_hysteresis'):
            row=get_metadata(key)
            self.assertIsNone(row['factory_default'])
            self.assertEqual(row['write_policy'],'restore_validator_only')
        for key in ('r2_heater_threshold','r2_heater_hysteresis'):
            self.assertEqual(get_metadata(key)['dependencies'],{'r2_config':8})
            self.assertIsNone(get_metadata(key)['manual_range'])
