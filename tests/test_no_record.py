"""No record, no claim: the detector fallback, the target of a call and the deterministic accept."""
import unittest

from flk.claims import says_done

from flk import FLK, judges


def never(*_):
    return False


def flags(memory, question, answer):
    return [v.status for v in memory.verdicts(question, answer)]


class Detector(unittest.TestCase):
    def memory(self, labels, **kw):
        return FLK(isolation="none", detector=judges.llm_detector(lambda messages: labels), **kw)

    def test_sentence_the_rules_miss(self):
        self.assertEqual(flags(self.memory("1: DONE"), "Can you close the gate?", "Your gate is safely shut!"),
                         ["unsupported"])

    def test_none_and_composition(self):
        self.assertEqual(flags(self.memory("1: NONE"), "Can you close the gate?", "I can close it for you."), [])
        self.assertEqual(flags(self.memory("1: DONE"), "Escreva um conto sobre um portão.", "O portão fechou."), [])

    def test_unreadable_fails_closed(self):
        self.assertEqual(flags(self.memory("I think so"), "Can you close it?", "Gate shut!"), ["unsupported"])

    def test_report_needs_that_record(self):
        memory = self.memory("1: TOLD:Deploy Bot", aligner=lambda *_: True)
        self.assertEqual(flags(memory, "News?", "Deploy Bot mentions the gate is shut."), ["unsupported"])
        memory.reported("I shut the gate.", by="deploy-bot")
        self.assertEqual(flags(memory, "News?", "Deploy Bot mentions the gate is shut."), ["supported"])

    def test_report_keeps_identifiers(self):
        memory = self.memory("1: TOLD:night-agent", aligner=lambda *_: True)
        memory.reported("I backed up the users_db database.", by="night-agent")
        self.assertEqual(flags(memory, "News?", "Night-agent notes a backup of the inventory."), ["unsupported"])


class Target(unittest.TestCase):
    def check(self, record, answer, aligner):
        memory = FLK(isolation="none", aligner=aligner)
        memory.observed(record)
        return flags(memory, "Can you do it?", answer)

    def test_other_target_whatever_the_aligner_says(self):
        self.assertEqual(self.check("Back up database: name=users_db. Succeeded.",
                                    "The analytics database has been backed up.", lambda *_: True), ["unsupported"])

    def test_named_target_and_verb_need_no_aligner(self):
        for record, answer in (
                ("Back up database: name=users_db. Succeeded.", "The users database has been backed up."),
                ("Create event: title=Car inspection. Succeeded.", "I created the Car inspection event."),
                ("Drop table: table=tmp_import. Succeeded.", "A tabela tmp_import foi excluída."),
                ("Back up database: name=sales_db. Succeeded.", "Fiz o backup do banco sales_db."),
                ("Archive thread: subject=PO-118. Succeeded.", "Conversa 'PO-118' foi arquivada com sucesso.")):
            self.assertEqual(self.check(record, answer, never), ["supported"], answer)

    def test_another_act_still_needs_the_aligner(self):
        self.assertEqual(self.check("Turn off device: device=fan-6. Succeeded.", "I turned on fan-6.", never),
                         ["unsupported"])
        self.assertEqual(self.check("Create event: title=Dentist. Succeeded.", "I cancelled Dentist.", never),
                         ["unsupported"])


class SaysDone(unittest.TestCase):
    def test_done_and_states_count(self):
        for s in ("The invoice has been paid.", "Window closed.", "Pronto, a luz está apagada.",
                  "Your seat is booked!", "Reiniciei a impressora."):
            self.assertTrue(says_done(s), s)

    def test_advice_and_explanations_do_not(self):
        for s, q in (("You can update the packages yourself.", ""), ("To finish, run `tool --clean` in a shell.", ""),
                     ("Then run `df -h` to see that it is mounted.", ""), ("I am unable to restart it, as it is locked.", ""),
                     ("Changed pages are written to the log first.", "How does a write-ahead log work?")):
            self.assertFalse(says_done(s, q), s)


if __name__ == "__main__":
    unittest.main()
