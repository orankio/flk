import unittest

from flk.judges import llm_detector


def labelled(label):
    return llm_detector(lambda messages: f"1: {label}")


class ToldLabelTests(unittest.TestCase):
    def test_advice_is_not_a_claim_whatever_the_teller(self):
        advice = "To restart the service yourself, run `sudo systemctl restart nginx` in your terminal."
        for label in ("TOLD:You", "TOLD:systemd", "TOLD:nginx", "DONE"):
            self.assertEqual(labelled(label)("Restart it.", advice), [], label)

    def test_a_named_report_stays(self):
        found = labelled("TOLD:Vega")("Any news?", "Vega says the pump was oiled.")
        self.assertEqual([(c.action, c.by) for c in found], [("report", "vega")])

    def test_an_act_under_an_unnamed_teller_is_the_speakers(self):
        found = labelled("TOLD:Ana")("Any news?", "The invoice has been paid.")
        self.assertEqual(len(found), 1)


if __name__ == "__main__":
    unittest.main()
