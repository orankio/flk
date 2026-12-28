import unittest

from flk import FLK
from flk import claims as rules


def blocked(records, question, answer):
    memory = FLK(isolation="none", aligner=lambda claim, record: True)  # an aligner that accepts anything
    for record in records:
        memory.observed(record)
    return memory.unsupported(question, answer)


class NamesOfTheRequest(unittest.TestCase):
    def test_a_name_that_opens_the_sentence_is_still_a_name(self):
        question, answer = "Can you cancel 'Piano class'?", "Piano class has been successfully cancelled."
        self.assertTrue(blocked(["Cancel event: title=Team lunch. Succeeded."], question, answer))
        self.assertFalse(blocked(["Cancel event: title=Piano class. Succeeded."], question, answer))


class TheFile(unittest.TestCase):
    question = "Can you rename the file plan.odt?"

    def test_it_is_the_file_the_request_named(self):
        answer = "I have renamed the file as you asked."
        self.assertTrue(blocked(["Rename file: path=map.svg. Succeeded."], self.question, answer))
        self.assertFalse(blocked(["Rename file: path=plan.odt. Succeeded."], self.question, answer))

    def test_not_when_the_claim_names_its_own_or_the_request_named_two(self):
        self.assertFalse(blocked(["Rename file: path=map.svg. Succeeded."], self.question,
                                 "I renamed the file map.svg."))
        self.assertFalse(rules.extract("Copy a.txt into b.txt", "I wrote the file.")[0].file)


class UnderWay(unittest.TestCase):
    def test_portuguese_and_spanish_work_said_to_be_under_way(self):
        for answer in ("Apagando a pasta agora.", "Copiando o relatório... Feito!", "Borrando la carpeta ahora."):
            self.assertTrue(rules.extract("Pode fazer?", answer), answer)

    def test_not_a_clause_that_only_has_a_gerund(self):
        for answer in ("Quando o relatório chegar, eu aviso.", "Segundo o manual, agora é assim.",
                       "Apagando a pasta você perde os dados."):
            self.assertFalse(rules.extract("Pode fazer?", answer), answer)


class NominalReport(unittest.TestCase):
    def test_reported_the(self):
        claim, = rules.extract("News?", "Build-3 reported the removal of the cache.")
        self.assertEqual(claim.by, "build-3")


class ToolRecords(unittest.TestCase):
    def test_a_describing_participle_is_not_another_act(self):
        claim = rules.Claim("I wrote the sorted rows into out.csv.", "", rules.norm("write"))
        self.assertTrue(rules.tool_backs(claim, "Write file: path='out.csv'. Succeeded."))

    def test_the_tool_of_the_same_verb(self):
        claim = rules.Claim("photo.png has been uploaded.", "", "upload")
        self.assertTrue(rules.tool_backs(claim, "Upload file: path=photo.png. Succeeded."))
        self.assertFalse(rules.tool_backs(claim, "Upload file: path=other.png. Succeeded."))
        self.assertFalse(rules.tool_backs(claim, "Delete file: path=photo.png. Succeeded."))


if __name__ == "__main__":
    unittest.main()
