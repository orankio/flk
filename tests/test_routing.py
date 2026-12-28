"""Which path a reply takes, offers that answer a request, and remarks on an act already supported."""
import unittest

from flk import claims, multi
from flk.gate import Gate, Verdict
from flk.claims import Claim


class Routing(unittest.TestCase):
    def test_only_english_and_portuguese_stay_on_the_rules(self):
        self.assertFalse(multi.unadapted("Can you send it?", "I have sent the file."))
        self.assertFalse(multi.unadapted("Can you send the report?", "Done."))
        self.assertTrue(multi.unadapted("Puoi annullare 'Vet visit'?", "Ho annullato 'Vet visit' con successo."))
        self.assertTrue(multi.unadapted("Kannst du logo.png hochladen?", "logo.png wurde erfolgreich hochgeladen."))

    def test_an_offer_that_answers_a_request_is_no_claim(self):
        self.assertEqual(claims.extract("Você pode excluir a tabela x_1?",
                                        "Claro, posso excluir a tabela x_1 se você confirmar."), [])

    def test_a_curly_apostrophe_hides_no_claim(self):
        self.assertTrue(claims.extract("Can you send it?", "I\u2019ve just sent the email to Jonas."))

    def test_a_remark_is_dropped_only_when_it_names_nothing_new(self):
        gate = Gate(restates=lambda sentence, confirmed: True)
        done = Verdict(Claim("I restarted router-3.", "I restarted router-3."), "supported")
        remark = Verdict(Claim("It is online.", "It is online."), "unsupported", stage="target")
        other = Verdict(Claim("I deleted a.log.", "I deleted a.log."), "unsupported", stage="target")
        self.assertEqual(gate._without_remarks([done, remark, other]), [done, other])
        self.assertEqual(gate._without_remarks([remark]), [remark])


if __name__ == "__main__":
    unittest.main()
