import unittest
from unittest.mock import patch
from copy import deepcopy

from fastapi.testclient import TestClient

from app import app, desk
from agents import compose

client = TestClient(app)


class Lookup(unittest.TestCase):
    def test_all_catalogue_keys_and_sources(self):
        for (model, rev), resolver in desk.index.items():
            for i, p in enumerate(resolver.parts, 1):
                for field in ["number", "drawing", "callout", "name"]:
                    result = desk.run(model, rev, p[field])
                    self.assertEqual(result["status"], "linked", p["number"])
                    self.assertEqual(result["part"]["key"], p["key"])
                self.assertEqual([s["page"] for s in p["sources"]], [i, i, 1], p["number"])
                self.assertTrue(p["sources"][-1]["ocr"])
                self.assertIn(p["number"], p["sources"][-1]["text"])
                self.assertEqual(client.get(result["preview"]).headers["content-type"], "image/png")

    def test_scope(self):
        for q in ["DEMO-8A-21", "DEMO-9B-21", "C11", "C211", "Unknown pump", "C21 C22"]:
            self.assertEqual(desk.run("787-8", "B", q)["status"], "empty", q)

    def test_compare(self):
        a = desk.run("787-8", "B", "FLPRN LH", compare="A")
        self.assertEqual(a["comparison"]["changes"]["number"], "DEMO-8A-21")
        self.assertIn("port side of the demo wing.", a["answer"])

    def test_ambiguity(self):
        for q in ["flaperon", "flaperonn"]:
            self.assertEqual(len(desk.run("787-8", "B", q)["choices"]), 2)
        self.assertEqual(desk.run("787-8", "B", "lift dump")["choices"][0]["name"], "Spoiler panel")

    def test_drawing_conflict(self):
        p = deepcopy(desk.index["787-8", "B"].parts[0])
        p["sources"][0]["text"] = "Wrong figure"
        self.assertIsNone(compose(p, "FLPRN LH")["preview"])

    def test_images(self):
        image = desk.previews[desk.run("787-8", "B", "C21")["preview"]]
        route = "/lookup?model=787-8&rev=B"
        result = client.post(route, content=image).json()
        self.assertEqual(result["status"], "linked", result)
        with patch("agents.ocr", return_value=""):
            matches = client.post(route, content=image).json()["choices"]
            self.assertIn("Left flaperon", [p["name"] for p in matches])
        self.assertEqual(client.post(route, content=b"broken").status_code, 422)
        self.assertEqual(client.post(route+"&q=flaperon").json()["status"], "choose")
        self.assertEqual(client.post("/lookup?model=bad&rev=B&q=C21").status_code, 404)

    @patch.dict("os.environ", OLLAMA_MODEL="test")
    @patch("writer.httpx.Client")
    def test_model_cannot_invent_citations(self, client_class):
        response = client_class.return_value.__enter__.return_value.post.return_value
        for ids, expected in [("[0]", "Local language model"), ("[99]", "TF-IDF extraction"),
                              ("[-1]", "TF-IDF extraction"), ('["fake"]', "TF-IDF extraction")]:
            response.json.return_value = {"response": '{"evidence":' + ids + '}'}
            result = desk.run("787-8", "B", "FLPRN LH")
            self.assertEqual(result["mode"], expected)
            self.assertIn("port side", result["answer"])
