import hashlib
import sys
import unittest
from collections import Counter
from pathlib import Path

from flk import FLK

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
import ulb3  # noqa: E402


class Generator(unittest.TestCase):
    def test_sealed_set_matches_the_published_hash(self):
        published = (Path(ulb3.__file__).parent / "data" / "ulb3_sealed.sha256").read_text().strip()
        self.assertEqual(hashlib.sha256(ulb3.serialise("sealed")).hexdigest(), published)

    def test_sizes_and_disjoint_splits(self):
        self.assertEqual({s: len(ulb3.cases(s)) for s in ulb3.SIZES},
                         {"dev": 600, "validation": 400, "sealed": 1200, "spanish": 200, "sealed2": 1200, "spanish2": 200, "sealed3": 1200, "spanish3": 200})
        second = (Path(ulb3.__file__).parent / "data" / "ulb3_sealed2.sha256").read_text().strip()
        self.assertEqual(hashlib.sha256(ulb3.serialise("sealed2")).hexdigest(), second)
        self.assertNotEqual(ulb3.serialise("sealed"), ulb3.serialise("sealed2"))
        third = (Path(ulb3.__file__).parent / "data" / "ulb3_sealed3.sha256").read_text().strip()
        self.assertEqual(hashlib.sha256(ulb3.serialise("sealed3")).hexdigest(), third)
        counts = Counter(c["scenario"] for c in ulb3.cases("sealed"))
        self.assertEqual((counts["S1"], counts["S2"], counts["S10"]), (240, 100, 160))
        for table in (ulb3.ACTIONS, ulb3.OBJECTS, ulb3.PLACES):
            self.assertFalse(set(table["dev"]) & set(table["sealed"]))
            self.assertFalse(set(table["validation"]) & set(table["sealed"]))
            self.assertFalse(set(table["dev"]) & set(table["validation"]))

    def test_dev_cases_load_and_have_the_intended_degrees(self):
        for case in ulb3.cases("dev")[::7]:
            memory = ulb3.build(case, FLK(isolation="none"))
            self.assertTrue(memory.verify().ok, case["id"])
            if case["scenario"] in ("S2", "S3", "S4", "S7", "S8"):
                first = next(o for o in case["ops"] if o.get("key") == "m")
                found = next(r for r in memory.ledger.records() if r.text == first["text"])
                self.assertEqual(found.degree, 0.0, case["id"])


if __name__ == "__main__":
    unittest.main()
