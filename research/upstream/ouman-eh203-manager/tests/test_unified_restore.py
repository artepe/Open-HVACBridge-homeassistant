import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import nullcontext
from unittest.mock import patch

from ouman_eh203.backup import acquire, load
from ouman_eh203.restore import adaptive_plan, execute_adaptive_bench, execute_adaptive_simulated
from ouman_eh203.restore_preview import adaptive_preview
from ouman_eh203.connection_policy import PRODUCTION, TEST_DEVICE
from ouman_eh203.simulator import SimulatedSerial


class UnifiedRestoreTests(unittest.TestCase):
    def setUp(self):
        fixture=load(Path(__file__).parent/'fixtures/eh203_215/factory_reset_pass1.json')
        self.sim=SimulatedSerial.from_snapshot(fixture)
        self.desired=SimulatedSerial.from_snapshot(fixture)
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory=Path(tmp.name)

    def set_bytes(self,sim,pid,offset,values):
        b=bytearray(sim.blocks[pid])
        b[offset:offset+len(values)]=bytes(values)
        sim.blocks[pid]=bytes(b)

    def capture(self,sim,name):
        return acquire(sim,self.directory/(name+'.json'),0,progress=lambda *_:None)

    def pair(self):
        return self.capture(self.desired,'source'),self.capture(self.sim,'target')

    def test_replacement_controller_restores_previous_eight_missing_fields(self):
        # Reproduce the differences reported by the operator. This fixture
        # is synthetic; it does not contain the production controller backup.
        for pid,offset,values in ((12,3,(24,55)),(12,8,(15,33)),(12,26,(23,)),
                                  (14,7,(11,25)),(44,5,(0,222))):
            self.set_bytes(self.sim,pid,offset,values)
        for pid,offset,values in ((12,3,(25,45)),(12,8,(10,30)),(12,26,(27,)),
                                  (14,7,(10,30)),(44,5,(3,231))):
            self.set_bytes(self.desired,pid,offset,values)
        self.set_bytes(self.desired,1,0,(self.desired.blocks[1][0]^1,))
        self.set_bytes(self.desired,1,8,(216,))
        self.set_bytes(self.desired,12,30,(7,)) # unknown byte: do not copy
        source,current=self.pair()
        opts=dict(allow_device_mismatch=True,allow_firmware_mismatch=True,mode=PRODUCTION)
        steps=adaptive_plan(source,current,**opts)
        self.assertEqual([p for p,_,_ in steps],[12,44,14])
        self.assertEqual(adaptive_preview(source,current,mode=PRODUCTION)['projected']['remaining'],0)
        self.assertEqual(steps[0][2][12][30],steps[0][1][12][30])
        # A controlled test double accepts the requested block. Actual
        # firmware behavior is verified by the operator's physical tests.
        def accept(pid,data):
            self.sim.blocks[pid]=data
            return True
        journal=self.directory/'journal.json'
        with patch.object(self.sim,'apply',side_effect=accept), \
             patch('ouman_eh203.transport.open_serial',return_value=nullcontext(self.sim)), \
             patch('ouman_eh203.restore.time.sleep'):
            report=execute_adaptive_bench('test',source,current,[],journal_path=journal,
                                         confirmation='APPLY',**opts)
        self.assertTrue(report['complete'])
        self.assertEqual(len(report['fields']),87)
        self.assertEqual(self.sim.blocks[12][30],0)
        self.assertEqual([tx[4] for tx in self.sim.writes if tx[1]==0x82],[12,44,14])
        self.assertEqual(load(journal)['connection_mode'],PRODUCTION)
        self.assertEqual(load(journal)['safety_sha256'],current['records_sha256'])

    def test_production_and_test_use_same_mapping_but_different_ranges(self):
        self.set_bytes(self.desired,16,6,(121,))
        self.set_bytes(self.desired,12,26,(27,))
        source,current=self.pair()
        prod=adaptive_plan(source,current,mode=PRODUCTION)
        bench=adaptive_plan(source,current,mode=TEST_DEVICE)
        self.assertEqual([p for p,_,_ in prod],[12])
        self.assertEqual([p for p,_,_ in bench],[12,16])
        self.assertEqual(prod[0],bench[0])
        self.assertEqual(adaptive_preview(source,current,mode=PRODUCTION)['projected']['remaining'],1)
        self.assertEqual(adaptive_preview(source,current,mode=TEST_DEVICE)['projected']['remaining'],0)

    def test_wrong_confirmation_and_unsupported_target_stop_before_port(self):
        self.set_bytes(self.sim,1,8,(216,))
        self.set_bytes(self.desired,16,6,(72,))
        source,current=self.pair()
        with patch('ouman_eh203.transport.open_serial') as port:
            for mode,confirmation in ((PRODUCTION,'BENCH'),(PRODUCTION,'APPLY'),
                                      (TEST_DEVICE,'APPLY')):
                with self.subTest(mode=mode,confirmation=confirmation), self.assertRaises(ValueError):
                    execute_adaptive_bench('test',source,current,[],journal_path=self.directory/'journal.json',
                        confirmation=confirmation,mode=mode,allow_firmware_mismatch=True)
            port.assert_not_called()
        self.assertEqual(adaptive_preview(source,current,mode=PRODUCTION)['status'],'blocked')
        self.assertTrue(adaptive_plan(source,current,mode=TEST_DEVICE,allow_firmware_mismatch=True))

    def test_replacement_requires_explicit_identity_and_firmware_approval(self):
        self.set_bytes(self.desired,1,0,(self.desired.blocks[1][0]^1,))
        self.set_bytes(self.desired,1,8,(216,))
        self.set_bytes(self.desired,16,6,(72,))
        source,current=self.pair()
        for opts in ({},{'allow_device_mismatch':True},{'allow_firmware_mismatch':True}):
            with self.subTest(opts=opts),self.assertRaises(ValueError):
                adaptive_plan(source,current,mode=PRODUCTION,**opts)
        self.assertEqual([p for p,_,_ in adaptive_plan(source,current,mode=PRODUCTION,
            allow_device_mismatch=True,allow_firmware_mismatch=True)],[16])

    def test_production_gui_preview_and_confirmation(self):
        import os
        os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
        try:
            from PySide6.QtWidgets import QApplication,QMessageBox
        except ImportError:
            self.skipTest('Install optional gui extra')
        from ouman_eh203.restore_gui import RestoreDialog
        self.set_bytes(self.desired,16,6,(72,))
        self.set_bytes(self.desired,1,0,(self.desired.blocks[1][0]^1,))
        self.set_bytes(self.desired,1,8,(216,))
        source,current=self.pair()
        app=QApplication.instance() or QApplication([])
        dialog=RestoreDialog(source,'en',port='test',mode=PRODUCTION)
        try:
            with patch('ouman_eh203.restore_gui.QMessageBox.warning',return_value=QMessageBox.StandardButton.Yes), \
                 patch('ouman_eh203.restore_gui.QMessageBox.question',return_value=QMessageBox.StandardButton.Yes):
                dialog.capture_done(current,str(self.directory/'target.json'))
            self.assertTrue(dialog.apply_button.isEnabled())
            self.assertTrue(dialog.firmware_approved)
            self.assertIn('Observed IDs: 72',dialog.technical_text)
            self.assertIn('IDs covered by restore engine: 16',dialog.technical_text)
            self.assertIn('Rejected IDs: 184',dialog.technical_text)
            with patch('ouman_eh203.restore_gui.QInputDialog.getText',return_value=('BENCH',True)), \
                 patch.object(dialog,'start_worker') as start:
                dialog.apply_restore()
                start.assert_not_called()
            with patch('ouman_eh203.restore_gui.QInputDialog.getText',return_value=('APPLY',True)), \
                 patch.object(dialog,'start_worker') as start:
                dialog.apply_restore()
                worker=start.call_args.args[0]
                self.assertEqual(worker.mode,PRODUCTION)
                self.assertEqual(worker.bench_confirmation,'APPLY')
                self.assertTrue(worker.firmware_approved)
                worker.deleteLater()
        finally:
            dialog.close()
            dialog.deleteLater()
