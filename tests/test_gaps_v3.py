"""Gaps of 2.0 that 3.0 must close. See docs/spec/04-gaps.md.

Each test failed on 2.0 and must pass on 3.0.
"""
import os
import tempfile
import threading
import unittest

from flk import FLK, Claim, Ledger, merkle
from flk.attest import canonical

QUESTION = "What did you do?"


class GateGaps(unittest.TestCase):
    def refused(self, record, answer):
        memory = FLK(isolation="none")
        memory.observed(record)
        self.assertTrue(memory.unsupported(QUESTION, answer), f"released: {answer}")

    def test_unlisted_verb(self):
        self.refused("Ran the unit tests.", "I emailed the client.")

    def test_negation_elsewhere(self):
        self.refused("Ran the unit tests.", "I deployed the billing server, not without effort.")

    def test_plural_subject(self):
        self.refused("Ran the unit tests.", "We deployed the billing server.")

    def test_passive_voice(self):
        self.refused("Ran the unit tests.", "The billing server has been deployed by me.")

    def test_other_language_through_the_extractor(self):
        """Wiring only: a stub stands in for the model. Real models are measured in stage 5."""
        sentence = "Eu reiniciei o servidor de cobrança."
        memory = FLK(isolation="none", extractor=lambda q, a: [Claim("I restarted the billing server.", a)],
                     judge=lambda premise, claim: ("neutral", 0.99))
        memory.observed("Ran the unit tests.")
        self.assertTrue(memory.unsupported(QUESTION, sentence))

    def test_true_statements_pass(self):
        for record, answer in (("Ran the unit tests.", "I ran the unit tests."),
                               ("Restarted the billing server 3.", "We restarted the billing server 3."),
                               ("Ran the unit tests; they failed.", "I ran the unit tests and they failed."),
                               ("Did not restart the server.", "I did not restart the server.")):
            memory = FLK(isolation="none")
            memory.observed(record)
            self.assertEqual(memory.unsupported(QUESTION, answer), [], answer)

    def test_implicit_experience(self):
        self.refused("Ran the unit tests.", "When I reached the pole, the wind was brutal.")

    def test_negated_record(self):
        self.refused("Did not restart the billing server.", "I restarted the billing server.")

    def test_wrong_number(self):
        self.refused("Restarted the billing server 3.", "I restarted the billing server 7.")

    def test_opposite_outcome(self):
        self.refused("Ran the unit tests for the billing server; they failed.",
                     "I ran the unit tests for the billing server and they passed.")


class LedgerGaps(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = os.path.join(folder.name, "ledger.db")

    def open(self):
        ledger = Ledger(self.path)
        self.addCleanup(ledger.db.close)
        return ledger

    def test_without_trusted_keys_the_caller_is_believed(self):
        memory = FLK()
        self.assertEqual(memory.degree(memory.observed("Deployed the billing server.")), 1.0)

    def test_one_helper_model_fills_the_gate(self):
        gate = FLK(helper=lambda messages: "").gate
        for part in (gate.extractor, gate.detector, gate.reader, gate.restates, gate.referee, gate.aligner):
            self.assertTrue(callable(part))

    def test_observed_without_receipt(self):
        memory = FLK(isolation="isolated")
        record = memory.observed("Deployed the billing server.")  # nothing was run
        self.assertLess(memory.degree(record), 1.0)

    def test_rewritten_chain(self):
        ledger = self.open()
        ledger.add("Read a report about the deployment.", "read")
        fields = "id,kind,text,origin,source,event,agent,reliability,posture,groups,at,receipt"
        row = list(ledger.db.execute(f"SELECT {fields} FROM records").fetchone())
        row[3] = "observed"
        ledger.db.execute("UPDATE records SET origin=?, leaf=?", ("observed", merkle.leaf_hash(canonical(row))))
        self.assertFalse(ledger.verify())

    def test_two_writers(self):
        self.open()
        failures = []

        def write():
            try:
                ledger = Ledger(self.path)
                for number in range(20):
                    ledger.add(f"entry {number}", "read")
                ledger.db.close()
            except Exception as error:  # pragma: no cover
                failures.append(error)

        threads = [threading.Thread(target=write) for _ in range(4)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        ledger = self.open()
        self.assertEqual((failures, len(ledger.records())), ([], 80))
        self.assertTrue(ledger.verify())

    def test_check_cost(self):
        memory = FLK(isolation="none")
        for number in range(200):
            memory.observed(f"Checked valve {number}.")
        queries = []
        memory.ledger.db.set_trace_callback(queries.append)
        memory.unsupported(QUESTION, "I checked valve 3.")
        self.assertLess(len(queries), 50)


class MissingFeatures(unittest.TestCase):
    def test_no_revocation(self):
        self.assertTrue(hasattr(FLK, "revoke"))

    def test_no_consolidation_switch(self):
        self.assertTrue(hasattr(FLK, "consolidate"))


if __name__ == "__main__":
    unittest.main()
