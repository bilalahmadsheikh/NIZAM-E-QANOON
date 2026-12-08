import asyncio

import pytest

from service.app.law_library import LawLibraryRag, quote_statute, statute_reference


class FakeLibrary(LawLibraryRag):
    async def _get(self, path, params=None):
        if path == "/v1/law/search":
            return {"as_of": "2026-11-24", "notice": "Check the official source.", "items": [{"instrument": {"id": "law-1", "title": "Evidence Act", "source_url": "https://example.test/law", "source_hash": "abc", "jurisdiction": "fed", "status": "in_force"}, "units": [{"id": "p-1", "kind": "section", "label": "10", "heading": "Proof"}]}]}
        assert path == "/v1/law/provisions/p-1/text"
        return {"as_of": "2026-11-24", "notice": "Check the official source.", "item": {"text_en": "Proof must be established by evidence."}}


def test_law_rag_returns_exact_provision_with_its_provenance():
    source = asyncio.run(FakeLibrary("http://127.0.0.1:8080").search("proof"))[0]
    assert source.text == "Proof must be established by evidence."
    assert source.title == "Evidence Act" and source.source_hash == "abc" and source.section == "Section 10 Proof"


def test_law_rag_rejects_credentialed_or_relative_urls():
    with pytest.raises(ValueError):
        LawLibraryRag("http://user:secret@localhost:8080")
    with pytest.raises(ValueError):
        LawLibraryRag("/not-a-library")


class NodeLibrary(FakeLibrary):
    async def _get(self, path, params=None):
        if path == "/v1/law/search": return await super()._get(path, params)
        return {"item": {"text_en": None}, "nodes": [{"depth": 0, "label": "10", "text_en": "Proof must be given."},
                                                   {"depth": 1, "label": "(a)", "text_en": "By evidence."}]}


def test_law_rag_reads_text_from_the_served_nodes():
    assert asyncio.run(NodeLibrary("http://127.0.0.1:8080").search("proof"))[0].text == "Proof must be given." + chr(10) + "(a) By evidence."


def test_statute_titles_name_their_sections_and_judgments_do_not():
    assert statute_reference("Code of Criminal Procedure, 1898, sections 161-162") == ("Code of Criminal Procedure", "1898", ["161", "162"])
    assert statute_reference("Code of Criminal Procedure, 1898, section 423(1)")[2] == ["423"]
    assert statute_reference("Qanun-e-Shahadat Order, 1984, Articles 117 and 122") == ("Qanun-e-Shahadat", "1984", ["117", "122"])
    assert statute_reference("Naveed Asghar and two others v. The State") is None


class StatuteLibrary(LawLibraryRag):
    async def _get(self, path, params=None):
        if path == "/v1/law/instruments":
            return {"items": [{"id": "law", "title": "Pakistan Penal Code", "year": 1860, "source_url": "https://example.test"}]}
        if path.endswith("/sections"):
            return {"items": [{"id": "p", "kind": "section", "label": "302", "heading": "Punishment"}], "next_cursor": None}
        return {"nodes": [{"text_en": "Exact words of the section."}]}


def test_a_statute_is_quoted_word_for_word():
    passages = asyncio.run(quote_statute(StatuteLibrary("http://127.0.0.1:8080"), "Pakistan Penal Code, 1860, section 302"))
    assert [(item["section"], item["text"]) for item in passages] == [("302", "Exact words of the section.")]
