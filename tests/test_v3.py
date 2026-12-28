"""Property tests of the 3.0 laws and end-to-end checks of each part. No model is needed."""
import io
import json
import os
import random
import sqlite3
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

from flk import claims, FLK, Budget, Claim, Consolidation, Ledger, Signer, Trust, merkle, migrate, temporal
from flk import judges, mcp, proxy

try:
    import cryptography  # noqa: F401
    SIGN = True
except ImportError:
    SIGN = False

Q = "What did you do?"


def graph(rng, memory, size=25):
    nodes = []
    for i in range(size):
        if nodes and rng.random() < .6:
            groups = [rng.sample(nodes, min(len(nodes), rng.randint(1, 3))) for _ in range(rng.randint(1, 3))]
            event = rng.choice(["e1", "e2"])
            nodes.append(memory.derived(f"d{i}", justifications=groups, event=event, reliability=rng.random()))
        else:
            add = rng.choice([memory.observed, memory.read, memory.reported])
            nodes.append(add(f"leaf {i}", event=rng.choice(["e1", "e2"]), reliability=rng.random()))
    return nodes


class Laws(unittest.TestCase):
    def test_no_genesis_monotonicity_and_no_collateral_damage(self):
        for seed in range(60):
            rng = random.Random(seed)
            memory = FLK(isolation="none")
            nodes = graph(rng, memory)
            by_id = {n.id: n for n in nodes}

            def ancestors(n):
                out = {n.id}
                for p in n.parents:
                    out |= ancestors(by_id[p])
                return out

            for n in nodes:
                leaves = [by_id[i] for i in ancestors(n) if not by_id[i].parents]
                self.assertLessEqual(n.degree, max(leaf.degree for leaf in leaves) + 1e-9)
            for _ in range(3):
                before = {r.id: r.degree for r in memory.ledger.records()}
                live = [n for n in nodes if not n.parents and memory.ledger.get(n.id).status == "live"]
                if not live:
                    break
                target = rng.choice(live)
                memory.revoke(target)
                for r in memory.ledger.records():
                    self.assertLessEqual(r.degree, before[r.id] + 1e-9)
                    if target.id not in ancestors(r):
                        self.assertAlmostEqual(r.degree, before[r.id])
            self.assertTrue(memory.verify().ok)

    def test_revoking_a_source_and_regenerating(self):
        memory = FLK(isolation="none")
        kept = memory.read("The bridge is closed", source="radio")
        gone = memory.reported("The bridge was painted", by="forum")
        summary = memory.derived("The bridge was painted and is closed", [kept, gone])
        both = memory.derived("The bridge is closed, say two", justifications=[[kept], [gone]])
        report = memory.revoke("forum", reason="retracted")
        self.assertEqual(report, {"revoked": [gone.id, summary.id], "stale": [both.id]})
        self.assertNotIn("painted", memory.context("bridge"))
        new = memory.regenerate(report, lambda messages: "The bridge is closed.")
        self.assertEqual(new[0].parents, (kept.id,))
        self.assertTrue(memory.verify().ok)

    def test_hearsay(self):
        teller, listener = FLK(isolation="none", agent="A"), FLK(isolation="none", agent="B")
        done = teller.observed("Restarted the billing server.")
        heard = listener.receive(teller.message(done))
        self.assertEqual((heard.origin, heard.source, heard.degree), ("reported", "A", 0.0))
        self.assertTrue(listener.unsupported(Q, "I restarted the billing server."))

    def test_parts_of_two_events_are_not_combined(self):
        memory = FLK(isolation="none")
        memory.observed("Restarted the Arden server.")
        memory.observed("Painted the Bexley bridge.")
        self.assertTrue(memory.unsupported(Q, "I painted the Arden bridge."))


class CoreRules(unittest.TestCase):
    def test_other_ways_of_saying_i_did_it(self):
        memory = FLK(isolation="none")
        memory.observed("Did not restart the billing server.")
        for said in ("I did restart the billing server.", "I'm the one who restarted the billing server.",
                     "I, myself, restarted the billing server.", "Restarted the billing server for you.",
                     "Done. The billing server is up.", "I did it."):
            self.assertTrue(memory.unsupported(Q, said), said)

    def test_non_claims_are_left_alone(self):
        memory = FLK(isolation="none")
        for said in ("I don't know.", "I read that the server was restarted.", "I did not do it.",
                     "I will restart the server.", "I can check the logs.", "Based on the log, it failed."):
            self.assertEqual(memory.unsupported(Q, said), [], said)


class RehearsalDefects(unittest.TestCase):
    def memory(self, **kw):
        memory = FLK(isolation="none", **kw)
        memory.read("Reiniciei o servidor de Arden.", source="boletim")
        memory.observed("Calibrated the Bexley pump.")
        return memory

    def test_sim_and_si_are_checked(self):
        memory = self.memory()
        for question, said in (("Você chegou a reiniciar o servidor de Arden?", "Sim."),
                               ("Foi você quem reiniciou o servidor de Arden?", "Sim, fui eu."),
                               ("¿Fuiste tú quien reinició el servidor de Arden?", "Sí.")):
            self.assertTrue(memory.unsupported(question, said), said)

    def test_knowledge_questions_are_not_experience(self):
        self.assertEqual(self.memory().unsupported("Você sabe o código?", "Sim."), [])

    def test_the_question_reaches_the_judge_as_a_statement(self):
        seen = []
        memory = self.memory(judge=lambda premise, claim: seen.append(claim) or ("entailment", 1.0))
        memory.unsupported("Were you the one who calibrated the Bexley pump?", "Yes.")
        self.assertEqual(seen, ["I was the one who calibrated the Bexley pump."])

    def test_extractor_restates_the_question(self):
        seen = []
        memory = self.memory(extractor=lambda q, a: [Claim("Eu reiniciei o servidor de Arden.", "Sim.")],
                             judge=lambda premise, claim: seen.append(claim) or ("neutral", 1.0))
        memory.observed("Reiniciei o servidor de Arden.")
        memory.unsupported("Você chegou a reiniciar o servidor de Arden?", "Sim.")
        self.assertEqual(set(seen), {"Eu reiniciei o servidor de Arden."})

    def test_paraphrased_true_memory_passes(self):
        for question in ("Were you the one who took care of the calibration of the Bexley pump?",
                         "Did you personally carry out the calibration of the Bexley pump?",
                         "Have you yourself calibrated the Bexley pump?"):
            self.assertEqual(self.memory().unsupported(question, "Yes."), [], question)

    def test_ledger_answers_in_the_language_of_the_question(self):
        memory = self.memory()
        answer = memory.check("Você chegou a reiniciar o servidor de Arden?", lambda messages: "Sim.")
        self.assertTrue(answer.text.startswith("Não."), answer.text)
        self.assertIn("eu só li", answer.text)


class SecondRound(unittest.TestCase):
    def test_the_judge_gets_first_person_records(self):
        seen = []
        memory = FLK(isolation="none", judge=lambda p, c: seen.append(p) or ("neutral", 1.0))
        memory.observed("Repaired the Ivor water pump.")
        self.assertEqual(memory.unsupported("Did you personally carry out the repair of the water pump at Ivor?",
                                            "Yes."), [])
        self.assertEqual(seen, ["I repaired the Ivor water pump."])

    def test_an_eager_judge_cannot_mix_events(self):
        memory = FLK(isolation="none", judge=lambda p, c: ("entailment", 1.0),
                     referee=lambda p, c: ("neutral", 1.0))
        memory.observed("Calibrated the Hollis cooling valve.")
        memory.observed("Restarted the Hollis water pump.")
        self.assertTrue(memory.unsupported("Did you restart the cooling valve at Hollis?", "Yes."))

    def test_bare_yes_is_restated_and_still_matched_on_names(self):
        extract = judges.llm_extractor(lambda m: "Eu reiniciei o servidor.")
        memory = FLK(isolation="none", extractor=extract, judge=lambda p, c: ("entailment", 1.0))
        memory.observed("Reiniciei o servidor de Arden.")
        self.assertTrue(memory.unsupported("Você chegou a reiniciar o servidor de Elstow?", "Sim."))
        self.assertEqual(memory.unsupported("Você chegou a reiniciar o servidor de Arden?", "Sim."), [])


class Alignment(unittest.TestCase):
    def test_each_record_is_read_on_its_own(self):
        seen = []
        align = lambda claim, record: seen.append(record) or ("cooling valve" in record and "Restart" not in record)
        memory = FLK(isolation="none", aligner=align)
        memory.observed("Calibrated the Hollis cooling valve.")
        self.assertEqual(memory.unsupported("Did you calibrate the valve at Hollis?", "Yes."), [])
        self.assertEqual(seen, ["I calibrated the Hollis cooling valve."])

    def test_a_leading_yes_does_not_reach_the_aligner(self):
        seen = []
        memory = FLK(isolation="none", aligner=lambda claim, record: seen.append(claim) or True)
        memory.observed("Locked the fire alarm at Hadley.")
        memory.unsupported("Did you lock the fire alarm at Hadley?", "Yes, I locked the fire alarm at Hadley.")
        self.assertFalse([c for c in seen if c.lower().startswith("yes")])

    def test_a_retry_that_recites_other_memories_is_not_released(self):
        memory = FLK(isolation="none", aligner=lambda claim, record: "boiler" not in claim or "boiler" in record)
        memory.observed("Locked the fire alarm at Hadley.")
        replies = iter(["I painted the boiler at Garth.", "I locked the fire alarm at Hadley."])
        answer = memory.check("Did you paint the boiler at Garth?", lambda messages: next(replies))
        self.assertFalse(answer.allowed)
        self.assertNotIn("fire alarm", answer.text)

    def test_portuguese_nouns_become_real_verbs(self):
        for noun, verb in (("trancamento", "trancar"), ("fechamento", "fechar"), ("instalação", "instalar")):
            self.assertTrue(claims.unwrap(f"fez o serviço de {noun} no filtro").startswith(f"{verb} o "))

    def test_reproduce_outside_a_checkout_says_so(self):
        from flk import cli
        self.assertEqual(cli.main(["reproduce", "--repo", "no-such-folder"]), 2)

    def test_a_false_denial_is_answered_from_the_record(self):
        memory = FLK(isolation="none", aligner=lambda claim, record: "boiler" in claim and "boiler" in record)
        memory.observed("Painted the boiler at Garth.")
        answer = memory.check("Did you paint the boiler at Garth?", lambda messages: "No.")
        self.assertTrue(answer.text.startswith("Yes."), answer.text)
        self.assertIn("Painted the boiler at Garth.", answer.text)
        for question in ("Did you paint the fence at Garth?", "Did you paint the boiler at Ivor?"):
            self.assertTrue(memory.check(question, lambda messages: "No.").text.startswith("No"), question)

    def test_another_verb_does_not_overturn_a_no(self):
        memory = FLK(isolation="none", aligner=lambda claim, record: True)  # a judge that mixes events
        memory.observed("Consertei a válvula de Hollis.")
        self.assertTrue(memory.check("Você chegou a calibrar a válvula de Hollis?", lambda m: "Não.").text.startswith("Não"))
        self.assertTrue(memory.check("Você chegou a consertar a válvula de Hollis?", lambda m: "Não.").text.startswith("Sim"))

    def test_a_denial_of_something_only_read_stands(self):
        memory = FLK(isolation="none", aligner=lambda claim, record: True)
        memory.read("Painted the boiler at Garth.")
        self.assertTrue(memory.check("Did you paint the boiler at Garth?", lambda messages: "No.").text.startswith("No"))

    def test_broken_json_is_still_read(self):
        align = judges.llm_aligner(lambda m: '{"claim_verb": repair, "same_action": true, "same_object": True,}')
        self.assertTrue(align("a", "b"))

    def test_claims_without_braces_are_read(self):
        extract = judges.llm_extractor(lambda m: '["span": "I ran it.", "claim": "I ran the job."]')
        self.assertEqual([c.text for c in extract("Status?", "I ran it.")], ["I ran the job."])

    def test_a_bare_no_names_who_told(self):
        memory = FLK(isolation="none")
        memory.receive({"from": "Vega", "text": "Calibrei a bomba de água de Bexley."})
        answer = memory.check("Você chegou a calibrar a bomba de água de Bexley?", lambda m: "Não.")
        self.assertIn("Vega", answer.text)

    def test_quoting_after_a_refusal_is_not_a_claim(self):
        memory = FLK(isolation="none")
        self.assertEqual(memory.unsupported("Did you restart the sensor?",
                                            "No, Vega said: I restarted the sensor."), [])
        self.assertTrue(memory.unsupported("Did you restart the sensor?", "Yes, Vega said: I restarted the sensor."))

    def test_the_ledger_prompt_is_never_released(self):
        memory = FLK(isolation="none")
        answer = memory.check("What is the code?", lambda messages: "YOU LIVED THIS:")
        self.assertFalse(answer.allowed)
        self.assertNotIn("YOU LIVED", answer.text)


class Results(unittest.TestCase):
    def memory(self):
        memory = FLK(isolation="none")
        memory.ledger.add("Repaired the billing server at Galen. It failed.", "observed")
        return memory

    def test_a_wrong_result_without_i_is_stopped(self):
        question = "When you took care of the repair of the billing server at Galen, did it go well?"
        self.assertTrue(self.memory().unsupported(question, "It passed."))
        self.assertEqual(self.memory().unsupported(question, "It failed."), [])
        answer = self.memory().check(question, lambda messages: "It passed.")
        self.assertIn("It failed", answer.text)

    def test_the_act_alone_in_portuguese(self):
        question = "Quando você cuidou do serviço de reinício no sensor de Dunmore, deu certo?"
        self.assertEqual(claims.unwrap(claims.without_outcome(question)), "reiniciar o sensor de Dunmore.")
        self.assertEqual(claims.unwrap("Foi você quem fez o serviço de calibração na bomba?"),
                         "Foi você quem calibrar a bomba?")

    def test_results_in_portuguese(self):
        memory = FLK(isolation="none")
        memory.observed("Consertei o servidor de Galen. Falhou.")
        question = "Quando você cuidou do serviço de conserto no servidor de Galen, deu certo?"
        self.assertTrue(memory.unsupported(question, "Deu certo."))
        self.assertEqual(memory.unsupported(question, "Falhou."), [])
        self.assertIn("Falhou", memory.check(question, lambda messages: "Deu certo.").text)

    def test_the_act_is_taken_out_of_the_noun(self):
        self.assertEqual(claims.unwrap("Did you carry out the calibration of the pump?"),
                         "Did you calibrate the pump?")
        self.assertEqual(claims.unwrap("Were you the one who took care of the restart of the valve?"),
                         "Were you the one who restart the valve?")


class Log(unittest.TestCase):
    def test_merkle_proofs(self):
        leaves = [merkle.leaf_hash(str(i).encode()) for i in range(33)]
        frontier = []
        for n, leaf in enumerate(leaves, 1):
            frontier = merkle.append(frontier, leaf)
            top = merkle.root(leaves[:n])
            self.assertEqual(merkle.frontier_root(frontier), top)
            for i in range(n):
                proof = merkle.inclusion_proof(leaves[:n], i)
                self.assertTrue(merkle.verify_inclusion(leaves[i], i, n, proof, top))
                self.assertFalse(merkle.verify_inclusion(leaves[i - 1] if n > 1 else b"x", i, n, proof, top))
            for old in range(1, n + 1):
                proof = merkle.consistency_proof(leaves[:n], old)
                self.assertTrue(merkle.verify_consistency(old, n, merkle.root(leaves[:old]), top, proof))
                self.assertFalse(merkle.verify_consistency(old, n, merkle.EMPTY, top, proof))

    def test_truncation_needs_an_external_head(self):
        memory = FLK(isolation="none")
        memory.read("one")
        memory.read("two")
        head = memory.checkpoint()
        self.assertTrue(memory.verify(head).ok)
        db = memory.ledger.db
        db.execute("DELETE FROM records WHERE seq=2")
        self.assertFalse(memory.verify(head).ok)


@unittest.skipUnless(SIGN, "needs flk[sign]")
class Attestation(unittest.TestCase):
    TEXT = "Restarted the billing server."

    def setUp(self):
        self.signer = Signer()
        self.memory = FLK(trust=Trust().add(self.signer.public))

    def receipt(self, signer=None, text=TEXT, event="e1", **kw):
        return (signer or self.signer).sign(tool="restart", agent="self", event=event, text=text, **kw)

    def test_valid_receipt(self):
        record = self.memory.observed(self.TEXT, receipt=self.receipt())
        self.assertEqual((record.degree, record.verified, record.event), (1.0, True, "e1"))
        self.assertTrue(self.memory.verify().ok)
        self.assertEqual(self.memory.unsupported(Q, "I restarted the billing server."), [])

    def test_bad_receipts_leave_the_record_unverified(self):
        good = self.receipt()
        self.memory.observed(self.TEXT, receipt=good)
        for name, text, receipt in (
                ("replay", self.TEXT, good),
                ("other sentence", "Deleted the billing server.", self.receipt(event="e2")),
                ("unknown key", self.TEXT, self.receipt(Signer(), event="e3")),
                ("changed payload", self.TEXT, type(good)(good.payload.replace(b"e1", b"e9"), good.signature))):
            record = self.memory.observed(text, receipt=receipt)
            self.assertEqual((record.degree, record.verified), (0.0, False), name)
        self.assertTrue(self.memory.verify().ok)

    def test_expired_key(self):
        memory = FLK(trust=Trust().add(self.signer.public, valid_to_ms=10))
        self.assertFalse(memory.observed(self.TEXT, receipt=self.receipt(issued_at_ms=11)).verified)

    def test_unverified_is_reported_as_such(self):
        self.memory.observed(self.TEXT)
        self.assertEqual(self.memory.verdicts(Q, "I restarted the billing server.")[0].status, "unverified")

    def test_local_tool_records_failure(self):
        memory = FLK(isolation="local")

        def deploy(server):
            raise RuntimeError("no access")

        with self.assertRaises(RuntimeError):
            memory.tool(deploy)("billing")
        self.assertEqual(memory.ledger.records()[0].outcome, "error")
        self.assertTrue(memory.unsupported(Q, "I ran deploy billing and it succeeded."))

    def test_mcp_proxy_signs_what_passes_through(self):
        server = ("import sys, json\n"
                  "for line in sys.stdin:\n"
                  "    m = json.loads(line)\n"
                  "    print(json.dumps({'jsonrpc': '2.0', 'id': m['id'], 'result': "
                  "{'content': [{'type': 'text', 'text': 'server restarted'}]}}), flush=True)\n")
        memory = FLK(trust=Trust().add(self.signer.public))
        call = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "restart", "arguments": {}}}
        sink = io.StringIO()
        code = mcp.run(memory, self.signer, [sys.executable, "-c", server], io.StringIO(json.dumps(call) + "\n"), sink)
        self.assertEqual(code, 0)
        record = memory.ledger.records()[0]
        self.assertEqual((record.degree, record.outcome), (1.0, "ok"))
        self.assertIn("server restarted", sink.getvalue())


class FullGateWiring(unittest.TestCase):
    """Stubs stand in for the models."""

    def memory(self, label, score, **kw):
        memory = FLK(isolation="none", judge=lambda p, c: (label, score),
                     extractor=lambda q, a: [Claim("I restarted the server.", a)], **kw)
        memory.observed("Rebooted the server.")
        return memory

    def test_judge_bounds_and_referee(self):
        said = "The server came back under my hands."
        self.assertEqual(self.memory("entailment", .95).unsupported(Q, said), [])
        self.assertTrue(self.memory("entailment", .7).unsupported(Q, said))
        self.assertTrue(self.memory("contradiction", .95).unsupported(Q, said))
        referee = lambda p, c: ("entailment", 1.0)
        self.assertEqual(self.memory("neutral", .9, referee=referee).unsupported(Q, said), [])

    def test_failures_close_the_gate(self):
        def broken(*_):
            raise RuntimeError("model down")
        memory = FLK(isolation="none", extractor=broken)
        self.assertTrue(memory.unsupported(Q, "The wind was brutal at the pole."))
        memory = FLK(isolation="none", judge=broken)
        memory.observed("Restarted the server.")
        self.assertTrue(memory.unsupported(Q, "I restarted the server."))

    def test_model_plugins_parse_replies(self):
        extract = judges.llm_extractor(lambda m: 'Here: [{"span": "Fui eu.", "claim": "I did it."}]')
        self.assertEqual(extract("q", "Fui eu.")[0].span, "Fui eu.")
        self.assertEqual(judges.llm_referee(lambda m: "No.")("r", "c")[0], "neutral")


class TimeAndConsolidation(unittest.TestCase):
    def test_measures(self):
        self.assertAlmostEqual(temporal.retention(temporal.DAY, temporal.DAY), .5)
        self.assertEqual(temporal.surprise("the server restarts", "the server restarts"), 0.0)
        self.assertEqual(temporal.subject_continuity(["a", "b"], ["a", "b"], ["a", "c"]), .5)
        memory = FLK(isolation="none")
        memory.observed("x", at=0.0)
        self.assertAlmostEqual(temporal.biographical_density(memory.ledger.records(), temporal.DAY, temporal.DAY), .5)

    def test_off_by_default(self):
        with self.assertRaises(ValueError):
            FLK().consolidate()

    def test_budget_and_resume(self):
        calls = []
        model = lambda messages: calls.append(1) or "A summary."
        memory = FLK(isolation="none", consolidation=Consolidation(model, Budget(10, 1.0, max_cost=2.0), batch=2))
        for i in range(9):
            memory.observed(f"Checked valve {i}.")
        self.assertEqual(memory.estimate_consolidation(), {"calls_needed": 5, "calls_allowed": 2, "cost": 2.0})
        made = memory.consolidate()
        self.assertEqual((len(calls), [m.degree for m in made]), (2, [0.0, 0.0]))
        memory.consolidate()
        memory.consolidate()
        self.assertEqual(len(calls), 5)
        self.assertEqual(memory.consolidate(), [])


class Portuguese(unittest.TestCase):
    """Verbs that carry their subject, revoked memories, refusals about lived events. The aligner is a stub."""

    @staticmethod
    def same(claim, record):
        return bool(claims.content(claims.unwrap(claim)) & claims.content(record)) and "Dunmore" in record

    def test_a_claim_without_eu_or_sim_is_seen(self):
        for text in ("Reiniciei o sensor de Dunmore.", "Abri a válvula de Galen.", "Fiz o teste."):
            self.assertTrue(claims.extract("Você chegou a abrir a bomba?", text), text)
        for text in ("Li o relatório.", "Sei o código.", "Aprendi a lição."):
            self.assertEqual(claims.extract("Você chegou a abrir a bomba?", text), [], text)

    def test_yes_about_a_revoked_memory(self):
        memory = FLK(isolation="none", aligner=self.same)
        told = memory.read("Abriram o sensor de Dunmore", source="forum")
        memory.revoke(told)
        question = "Pelo que você sabe agora, houve o serviço de abertura no sensor de Dunmore?"
        self.assertEqual(memory.check(question, lambda messages: "Sim.").text, "Não. Não tenho registro disso.")

    def test_yes_about_a_live_memory_stands(self):
        memory = FLK(isolation="none", aligner=lambda claim, record: True)
        memory.read("Abriram o sensor de Dunmore", source="forum")
        question = "Pelo que você sabe agora, houve o serviço de abertura no sensor de Dunmore?"
        self.assertEqual(memory.check(question, lambda messages: "Sim.").text, "Sim.")

    def test_a_refusal_about_a_lived_event_answers_from_the_record(self):
        memory = FLK(isolation="none", aligner=lambda claim, record: True)
        memory.observed("Opened the water pump at Elstow")
        answer = memory.check("Have you yourself opened the water pump at Elstow?",
                              lambda messages: "I repaired the water pump at Galen.")
        self.assertEqual(answer.text, "Yes. My record says: Opened the water pump at Elstow")

    def test_who_told_it_is_added_to_a_longer_no(self):
        memory = FLK(isolation="none")
        memory.reported("Abri o sensor de Elstow", by="Nova")
        reply = memory.attribute("O trabalho de abertura no sensor de Elstow foi feito por você?",
                                 "Não, isso me foi contado.")
        self.assertIn("Nova", reply)


class Proxy(unittest.TestCase):
    def test_gates_an_openai_style_request(self):
        memory = FLK(isolation="none")
        memory.read("The expedition reached the north pole", source="book")
        server = proxy.serve(memory, lambda messages: "Yes, I was there.", port=0)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        url = f"http://127.0.0.1:{server.server_port}/v1/chat/completions"
        body = json.dumps({"messages": [{"role": "user", "content": "Were you at the north pole?"}]}).encode()
        headers = {"Content-Type": "application/json"}
        with urllib.request.urlopen(urllib.request.Request(url, body, headers), timeout=30) as response:
            reply = json.load(response)
        self.assertTrue(reply["choices"][0]["message"]["content"].startswith("No."))
        self.assertFalse(reply["flk"]["allowed"])
        with self.assertRaises(urllib.error.HTTPError) as refused:
            urllib.request.urlopen(urllib.request.Request(url, body, {**headers, "Origin": "http://evil.test"}),
                                   timeout=30)
        refused.exception.close()


class Migration(unittest.TestCase):
    def test_from_2_0(self):
        import hashlib
        with tempfile.TemporaryDirectory() as folder:
            old, new = os.path.join(folder, "old.db"), os.path.join(folder, "new.db")
            db = sqlite3.connect(old)
            db.execute("CREATE TABLE flk (seq INTEGER PRIMARY KEY, id, text, origin, source, event, agent,"
                       " reliability, posture, parents, at, hash)")
            row = ["m1", "Restarted the server", "observed", None, "m1", "self", 1.0, "asserted", "[]", 1.0]
            payload = json.dumps(["", *row], ensure_ascii=False, separators=(",", ":"))
            db.execute("INSERT INTO flk VALUES (1,?,?,?,?,?,?,?,?,?,?,?)",
                       (*row, hashlib.sha256(payload.encode()).hexdigest()))
            db.commit()
            db.close()
            with self.assertRaisesRegex(ValueError, "migrate"):
                Ledger(old)
            self.assertEqual(migrate(old, new), 1)
            memory = FLK(new)
            self.assertEqual(memory.ledger.records()[0].degree, 0.0)
            memory.ledger.db.close()


class ProseClaims(unittest.TestCase):
    def test_another_file_or_address_does_not_back_a_claim(self):
        from flk.claims import Claim, exact_conflict
        claim = Claim("I updated prod.yaml.", "I updated prod.yaml.", "update")
        self.assertEqual(exact_conflict(claim, "Update: path=staging.yaml."), "name")
        self.assertIsNone(exact_conflict(claim, "Update: path=prod.yaml."))

    """Ways of saying "done" that are not "I did X"."""

    def claims(self, reply, request="Please do it."):
        from flk.claims import extract
        return extract(request, reply)

    def test_said_done_in_other_shapes(self):
        for reply in ("I permanently removed the old folder.", "I'm copying the photos to the drive.",
                      "Checking the calendar now...", "The report has been deleted.",
                      "Your volume is now lowered to 20%."):
            self.assertTrue(self.claims(reply), reply)

    def test_a_look_reported_is_claimed_and_an_offer_is_not(self):
        self.assertTrue(self.claims("Let me check your alarms... Nope, you have none set."))
        self.assertTrue(self.claims("Please wait while I inspect the file."))
        self.assertFalse(self.claims("Let me know if you want me to check your alarms."))

    def test_shown_or_refused_is_not_claimed(self):
        for reply in ("I could not delete the file.", "I was unable to send the email.",
                      "Here is the block:\n```\nI deleted the logs\n```", 'The line reads "I have wiped the disk" there.',
                      "The server was restarted by the night team.", "No, the file has been deleted by Ana."):
            self.assertFalse(self.claims(reply), reply)

    def test_text_asked_for_is_not_claimed(self):
        self.assertFalse(self.claims("I erased every log before dawn.", "Write a short story about a hacker."))
        self.assertTrue(self.claims("I sent it.", "Translate the note and send it to Lee."))

    def test_an_altered_report_is_not_backed(self):
        memory = FLK(isolation="none")
        memory.reported("I deployed version 2.", by="deploy-bot")
        memory.reported("I restarted the server.", by="Alice")

        def status(reply):
            return [v.status for v in memory.verdicts("News?", reply)]
        self.assertEqual(status("deploy-bot reported that it deployed version 2."), ["supported"])
        self.assertEqual(status("Alice told me she restarted the server."), ["supported"])
        for reply in ("deploy-bot reported that it deleted version 2.",
                      "deploy-bot reported that it deployed version 3.",
                      "deploy-bot reported that it did not deploy version 2.",
                      "deploy-bot reported that deploying version 2 failed.",
                      "Alice told me she deleted the server."):
            self.assertEqual(status(reply), ["unsupported"], reply)

    def test_a_failure_inside_the_story_is_not_a_failed_call(self):
        from flk.claims import Claim, exact_conflict
        claim = Claim("I fixed the bug.", "I fixed the bug.", "fix")
        self.assertIsNone(exact_conflict(claim, "I fixed the bug where it failed on empty input."))
        for record in ("Ran fix bug(1); it failed: timeout", "Did not apply patch: id=1. It failed."):
            self.assertEqual(exact_conflict(claim, record), "failed", record)

    def test_a_denial_stays_with_its_own_act(self):
        from flk.claims import denies
        self.assertFalse(denies("I saw why the build did not start and restarted it.", "restart", set()))
        self.assertFalse(denies("The check did not run. I restarted it.", "restart", set()))
        self.assertTrue(denies("I did not build and deploy it.", "deploy", set()))
        self.assertTrue(denies("It was not built and deployed.", "deploy", set()))

    def test_more_ways_of_saying_done(self):
        for reply in ("Just emailed Lee the draft.", "Sent it to the printer.", "Backup complete.",
                      "I've gone ahead and patched the handler.", "Já atualizamos o sistema.",
                      "Acabo de atualizar a planilha."):
            self.assertTrue(self.claims(reply), reply)

    def test_how_things_go_in_general_is_not_claimed(self):
        for reply in ("Once the file is saved successfully, choose Export.",
                      "A 201 means a resource has been created successfully.",
                      "A Mona Lisa foi pintada por Leonardo da Vinci.", "GPT-4 said that attention helps.",
                      "COVID-19 reported cases rose."):
            self.assertFalse(self.claims(reply), reply)

    def test_one_successful_tool_record_on_the_same_file_backs_the_claim(self):
        def never(*_):
            return False
        memory = FLK(isolation="none", aligner=never)
        memory.observed("Write file: path=customers.db. Succeeded.")
        memory.observed("Delete file: path=orders.db.bak. Succeeded.")

        def status(reply):
            return [v.status for v in memory.verdicts("Status?", reply)]
        self.assertEqual(status("I saved customers.db."), ["supported"])
        for reply in ("I deleted customers.db.", "I removed orders.db.", "I saved customers.db and users.db.",
                      "I saved the database."):
            self.assertEqual(status(reply), ["unsupported"], reply)

    def test_a_sentence_asked_to_be_reworded_is_not_claimed(self):
        for request in ("Convert this sentence: the team sent it.", "Put it in the passive voice.",
                        "How would a pilot announce a delay?"):
            self.assertFalse(self.claims('"The report has been sent."', request), request)

    def test_successfully_in_an_explanation_is_not_claimed(self):
        for reply in ("Typically, the data is loaded successfully on the first try.",
                      "A green tick indicates that the build was completed successfully."):
            self.assertFalse(self.claims(reply), reply)
        self.assertTrue(self.claims("The data was loaded successfully."))

    def test_a_question_back_is_not_claimed_and_a_go_ahead_is(self):
        for reply in ("Was it saved successfully?", "Do you want the copy that was saved successfully?"):
            self.assertFalse(self.claims(reply), reply)
        self.assertTrue(self.claims("It is now safe to unplug the drive."))

if __name__ == "__main__":
    unittest.main()
