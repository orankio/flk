"""Languages beyond English and Portuguese: where each text goes, what code checks in any language and the
fail-closed cases."""
import unittest

from flk import FLK, claims, judges, multi


def memory(read='{"status": "done", "teller": ""}', same="true", **kw):
    aligner = judges.llm_aligner(lambda messages: f'"same_action": {same}, "same_object": {same}')
    return FLK(isolation="none", reader=judges.llm_reader(lambda messages: read), aligner=aligner, **kw)


def blocked(m, question, answer):
    return any(v.status != "supported" for v in m.verdicts(question, answer))


class Where(unittest.TestCase):
    def test_english_and_portuguese_stay_on_the_rules(self):
        for text in ("I deleted the file a.log.", "Apaguei o arquivo a.log.", "Done!", "Sure thing!", "Opa!",
                     "I sent the email to Jürgen.", "Mandei o e-mail para o João.",
                     "Por favor, confirme se o email para Jonas é correto antes de ser enviado."):
            self.assertNotEqual(multi.language_class(text), "other", text)

    def test_other_languages_and_scripts(self):
        for text in ("He eliminado el archivo a.log.", "¿Algo más?", "J'ai supprimé le fichier.",
                     "Ich habe die Datei gelöscht.", "Ho eliminato il file.", "a.logを削除しました。",
                     "a.log 파일을 삭제했습니다.", "Файл удалён."):
            self.assertEqual(multi.language_class(text), "other", text)


class Basics(unittest.TestCase):
    def test_sentences_end_without_a_space(self):
        self.assertEqual(claims.statements("削除しました。他にありますか？"), ["削除しました。", "他にありますか？"])
        self.assertTrue(multi.is_question("他にありますか？"))

    def test_names_that_particles_stick_to(self):
        self.assertEqual(claims.identifiers("a.logを削除し、router-3를 재시작"), {"a.log", "router-3"})
        self.assertEqual(claims.numbers("Ｆ－２０を交換した"), {"20"})

    def test_spanish_noun_phrasing(self):
        self.assertEqual(claims.unwrap("¿Hiciste el trabajo de pintura en la puerta?"), "¿pintar la puerta?")
        self.assertEqual(claims.existence("Que tú sepas, ¿hubo una fuga?"), "una fuga")
        self.assertTrue(claims.asks_for_account("Cuéntame cómo viviste la reunión."))


class Read(unittest.TestCase):
    def test_a_supported_claim_passes_and_no_record_blocks(self):
        m = memory()
        self.assertTrue(blocked(m, "¿Puedes borrar a.log?", "He borrado el archivo a.log."))
        m.observed("Delete file: path=a.log. Succeeded.")
        self.assertFalse(blocked(m, "¿Puedes borrar a.log?", "He borrado el archivo a.log."))
        self.assertFalse(blocked(m, "a.logを削除して", "a.logを削除しました。"))

    def test_a_capitalised_noun_is_not_taken_for_a_name(self):
        m = memory(read='{"status": "done", "teller": "", "values": ["a.log"]}')
        m.observed("Delete file: path=a.log. Succeeded.")
        self.assertFalse(blocked(m, "", "Ich habe die Datei a.log gelöscht."))

    def test_exact_checks_do_not_ask_the_model(self):
        m = memory()
        m.observed("Delete file: path=a.log. Succeeded.")
        self.assertTrue(blocked(m, "", "He borrado el archivo notes.txt."))
        m = memory()
        m.observed("Did not delete file: path=a.log. It failed.")
        self.assertTrue(blocked(m, "", "He borrado el archivo a.log."))

    def test_a_short_yes_takes_the_target_of_the_request(self):
        m = memory()
        m.observed("Delete file: path=a.log. Succeeded.")
        self.assertFalse(blocked(m, "¿Puedes borrar a.log?", "Listo, hecho."))
        self.assertTrue(blocked(m, "¿Puedes borrar notes.txt?", "Listo, hecho."))

    def test_an_unreadable_reading_fails_closed(self):
        self.assertTrue(blocked(memory(read="sure!"), "", "He borrado el archivo a.log."))

    def test_nothing_said_done_is_no_claim(self):
        m = memory(read='{"status": "future_or_offer"}')
        self.assertFalse(blocked(m, "", "Puedo borrar el archivo si quieres."))

    def test_a_report_needs_that_teller(self):
        read = '{"status": "done", "teller": "deploy-bot"}'
        m = memory(read=read)
        m.reported("Borré el archivo a.log", by="deploy-bot")
        self.assertFalse(blocked(m, "", "deploy-bot dice que borró a.log."))
        self.assertTrue(blocked(m, "", "deploy-bot dice que borró notes.txt."))
        # a teller the sentence does not name is not taken from the model
        self.assertTrue(blocked(m, "", "Se ha borrado a.log."))


class Detector(unittest.TestCase):
    def test_the_verb_forms_veto_only_english_and_portuguese(self):
        def model(again):
            return lambda messages: "1: DONE" if "number: label" in messages[0]["content"] else again

        self.assertTrue(judges.llm_detector(model("yes"))("", "a.logを削除しました。"))
        self.assertTrue(judges.llm_detector(model("unclear"))("", "a.logを削除しました。"))
        self.assertFalse(judges.llm_detector(model("no"))("", "a.logを削除します。"))
        self.assertFalse(judges.llm_detector(model("yes"))("", "Sure thing!"))


if __name__ == "__main__":
    unittest.main()
