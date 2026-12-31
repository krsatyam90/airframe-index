"""A bounded lookup workflow. Only the revision tool can read a second index."""
import re
from difflib import SequenceMatcher

from sklearn.feature_extraction.text import TfidfVectorizer

from writer import plan
from documents import cited, ingest, normal, ocr, visual

FIELDS = ("number", "drawing", "callout")
IGNORE = set("what which where is the a an of for find show me give part number drawing callout system description please".split())


def names(part):
    return [normal(x) for x in [part["name"], *part["aliases"].split("|")] if x.strip()]


class Resolver:
    def __init__(self, parts):
        self.parts = parts
        self.model = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)
        self.matrix = self.model.fit_transform([
            " ".join(names(p) + [p["system"]] + [s["text"] for s in p["sources"]])
            for p in parts
        ])

    def resolve(self, query, image=False):
        q = normal(query)
        if not q:
            return [], "No readable input"
        hits = [p for p in self.parts if any(cited(p[k], q) for k in FIELDS)]
        # Treat demo codes as hard constraints even when the surrounding words match.
        codes = re.findall(r"\b(?:(?:demo|fig)\s*\d+[a-z]\s*\d+|c\d+)\b", q)
        if image and re.search(r"\b(?:demo|fig)\b", q) and not any(
                c.startswith(("demo", "fig")) for c in codes):
            return [], "Unreadable identifier"
        if codes and not image and len(re.findall(r"\d+", q)) != sum(len(re.findall(r"\d+", x)) for x in codes):
            return [], "Unknown identifier"
        if codes:
            hits = [p for p in self.parts if all(
                any(normal(p[k]).replace(" ", "") == code.replace(" ", "") for k in FIELDS)
                for code in codes)]

            return hits, "Identifier check"
        if hits or any(c.isdigit() for c in q):
            return hits, "Exact identifiers only"
        words = " ".join(w for w in q.split() if w not in IGNORE)
        if not words:
            return [], "Enter a name or identifier"
        exact = [p for p in self.parts if words in names(p)]
        if exact:
            return exact, "Catalogue notation"
        if image or len(words) < 4:
            return [], "No exact label"
        scores = (self.matrix @ self.model.transform([words]).T).toarray().ravel()
        ranked = []
        for p, score in zip(self.parts, scores):
            similarity = max(SequenceMatcher(None, words, n).ratio() for n in names(p))
            rank = max(float(score), similarity if similarity >= .81 else 0)
            if any(cited(words, source["text"]) for source in p["sources"]):
                rank = max(rank, .85)
            if rank >= .26:
                ranked.append((rank, p))
        ranked.sort(key=lambda pair: -pair[0])
        return [p for score, p in ranked if score >= ranked[0][0] - .09], "Suggested matches"


def verify(part):
    """Require a matching number, figure and callout for a drawing preview."""
    sources = part["sources"]
    def valid(source):
        return all(cited(part[k], source["text"]) for k in FIELDS)

    drawings = [s for s in sources if s["kind"] == "Drawing"]
    manuals = [s for s in sources if s["kind"] == "Manual" and valid(s)]
    drawing = drawings[0] if len(drawings) == 1 and valid(drawings[0]) else None
    sentences = []
    for source in manuals:
        lines = source["text"].splitlines()
        body = [line for line in lines if not any(cited(part[k], line) for k in FIELDS)
                and "SYNTHETIC" not in line and line.strip() != part["system"]]
        for line in re.split(r"(?<=\.) +", " ".join(body)):
            if line.endswith(".") and len(line.split()) >= 4:
                sentences.append((line, source))
    return drawing, sentences


def compose(part, query):
    drawing, evidence = verify(part)
    answer = f'{part["name"]} is listed under {part["system"]} as {part["number"]} [1].'
    mode = "Catalogue"
    if evidence:
        model = TfidfVectorizer()
        vectors = model.fit_transform([s for s, _ in evidence] + [query])
        best = (vectors[:-1] @ vectors[-1].T).toarray().argmax()
        selected = plan(query, [sentence for sentence, _ in evidence])
        mode = "Local language model" if selected else "TF-IDF extraction"
        for index in selected or [best]:
            sentence, source = evidence[index]
            answer += f' {sentence} [{part["sources"].index(source)+2}]'
    else:
        answer += " No matching description found."
    if drawing:
        answer += (f' See {part["drawing"]}, callout {part["callout"]} '
                   f'[{part["sources"].index(drawing)+2}].')
    else:
        answer += " Drawing missing or inconsistent. Check the originals."
    return dict(answer=answer, mode=mode, preview=drawing and drawing["url"],
                status="linked" if drawing and evidence else "partial", part=part)


class Desk:
    def __init__(self, root):
        self.previews = {}
        self.index = {}
        for file in sorted(root.glob("*/*/catalog.xlsx")):
            model, rev = file.relative_to(root).parts[:2]
            self.index[model, rev] = Resolver(ingest(file.parent, self.previews))
        self.features = {s["url"]: visual(self.previews[s["url"]])
                         for index in self.index.values() for p in index.parts
                         for s in p["sources"] if s["kind"] == "Drawing"}
        if not self.index:
            raise ValueError("Expected <model>/<revision>/catalog.xlsx")

    def run(self, model, rev, query="", image=None, compare=None):
        resolver = self.index[model, rev]
        trace = [f"Scope · {model} / {rev}"]
        if image:
            query = ocr(image)
            trace.append("OCR · image label")
        hits, method = resolver.resolve(query, bool(image))
        if image and not hits and not re.search(r"\d", query):
            feature = visual(image)
            for p in resolver.parts:
                drawing, _ = verify(p)
                if drawing and feature @ self.features[drawing["url"]] > .87:
                    hits.append(p)
            method = "Suggested matches"
            trace.append("Vision · layout similarity")
        trace.append(f"Resolver · {method}")
        result = dict(model=model, revision=rev, trace=trace,
                      notice="Research only. Never use for maintenance or parts selection.")
        if not hits or len(hits) > 1 or method == "Suggested matches":
            return dict(result, status="choose" if hits else "empty",
                        choices=[{k: p[k] for k in ("name", "number")} for p in hits])
        part = hits[0]
        trace.append(f'Retriever · {len(part["sources"])} pages')
        result.update(compose(part, query))
        trace.append("Verifier · " + result["status"])
        trace.append("Writer · " + result["mode"])
        if compare and compare != rev:
            other = next((p for p in self.index[model, compare].parts if p["key"] == part["key"]), None)
            result["comparison"] = dict(revision=compare, row=other and other["row"],
                changes={k: other[k] for k in (*FIELDS, "system", "name")
                         if other and other[k] != part[k]})
            trace.append(f"Compare · {compare}")
        return result
