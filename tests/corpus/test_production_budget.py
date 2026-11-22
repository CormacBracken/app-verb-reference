"""Per-ticket authorization preserves actual costs and uncertain exposure."""
import tempfile
import subprocess
import sys
import unittest
from pathlib import Path
from tooling.corpus.common import write, read
from tooling.production.budget import remaining, ticket_cap


class ProductionBudgetTests(unittest.TestCase):
    def test_supervisor_saves_compact_completion_and_propagates_failure(self):
        with tempfile.TemporaryDirectory() as folder:
            for code in (0,7):
                result = subprocess.run([sys.executable,'-m','tooling.production.supervise',
                    '--directory',folder,'--',sys.executable,'-c',
                    f'print("saved output"); raise SystemExit({code})'],capture_output=True,text=True)
                self.assertEqual(code,result.returncode,result.stderr)
                checkpoint = read(Path(folder)/'job-status.json')
                self.assertEqual('succeeded' if code == 0 else 'failed',checkpoint['state'])
                self.assertEqual(code,checkpoint['exitCode'])
            self.assertEqual(2,(Path(folder)/'job.log').read_text().count('saved output'))

    def test_separate_ticket_caps_preserve_reserved_exposure(self):
        for suffix, cap in (('5', 8), ('6', 6), ('7', 6)):
            self.assertEqual(cap,ticket_cap('app-5u1.2.2.'+suffix))
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)
            write(directory/'paid-usage.json',{'priorTicketSpendUSD':1,'calls':[
                {'name':'settled','actualCostUSD':1.5,'reservedMaxCostUSD':2},
                {'name':'uncertain','reservedMaxCostUSD':.25}]})
            (directory/'uncertain.reserved').write_text('.25')
            (directory/'orphan.reserved').write_text('.125')
            self.assertEqual(5.125,remaining(directory,'app-5u1.2.2.5'))
        with self.assertRaises(KeyError): ticket_cap('unapproved-ticket')
