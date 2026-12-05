import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from page import render
from validate import validate

SPANISH = json.loads((ROOT / "i18n" / "es.json").read_text(encoding="utf-8"))
ENGLISH = json.loads((ROOT / "i18n" / "en.json").read_text(encoding="utf-8"))
TLDR = {"type": "tldr", "headline": "El F1 sube"}
MARKUP = '<img src=x onerror="alert(1)">'
ESCAPED = "&lt;img src=x onerror=&quot;alert(1)&quot;&gt;"


def note(**fields):
    return {"type": "note", "text": "Todo en orden.", **fields}


def cards(*items):
    return {"type": "cards", "items": list(items)}


def caveats(*items):
    return {"type": "caveats", "items": list(items)}


def table_with_sample(n, what="usuarios"):
    columns = [{"key": "f1", "label": "F1"}]
    return {"type": "table", "columns": columns, "rows": [{"f1": 0.8}], "sample": {"n": n, "what": what}}


def kpi(before, after, better=None):
    item = {"label": "F1", "before": before, "after": after}
    return {"type": "kpi-delta", "items": [{**item, "better": better} if better else item]}


def decision(status=None):
    item = {"decision": "Usar 0,05", "status": status} if status else {"decision": "Usar 0,05"}
    return {"type": "decisions", "items": [item]}


def blocks_of(html, kind):
    return re.findall(rf'<section class="block" data-block="{kind}">.*?</section>', html, re.DOTALL)


def small_sample(n, what, text=SPANISH):
    return text["small_sample"].format(n=n, what=what)


class PageTest(unittest.TestCase):
    def page(self, *blocks, lang="es", **fields):
        report = {"lang": lang, **fields, "blocks": [TLDR, *blocks]}
        self.assertEqual(validate(report, ENGLISH if lang == "en" else SPANISH), [])
        return render(report)

    def only_block(self, html, kind):
        found = blocks_of(html, kind)
        self.assertEqual(len(found), 1, f"{len(found)} bloques {kind}")
        return found[0]


class CardsTest(PageTest):
    def test_card_shows_title_text_and_chips(self):
        item = {"title": "Datos", "text": "48 210 clientes", "chips": ["tabular", "desbalanceado"]}
        block = self.only_block(self.page(cards(item)), "cards")
        self.assertIn("<h3>Datos</h3>", block)
        self.assertIn("48 210 clientes", block)
        self.assertIn("tabular", block)
        self.assertIn("desbalanceado", block)

    def test_card_with_only_a_title(self):
        block = self.only_block(self.page(cards({"title": "Semillas"})), "cards")
        self.assertIn("<h3>Semillas</h3>", block)
        self.assertNotIn("<p>", block)
        self.assertNotIn("chip", block)

    def test_every_card_is_shown(self):
        block = self.only_block(self.page(cards({"title": "Uno"}, {"title": "Dos"}, {"title": "Tres"})), "cards")
        self.assertEqual(block.count("<h3>"), 3)


class NoteTest(PageTest):
    def test_info_is_the_default_tone(self):
        block = self.only_block(self.page(note()), "note")
        self.assertIn("ℹ", block)
        self.assertNotIn("✓", block)
        self.assertIn("Todo en orden.", block)

    def test_good_tone(self):
        block = self.only_block(self.page(note(tone="good")), "note")
        self.assertIn("✓", block)
        self.assertNotIn("ℹ", block)

    def test_tones_look_different(self):
        info = self.only_block(self.page(note(tone="info")), "note")
        good = self.only_block(self.page(note(tone="good")), "note")
        self.assertNotEqual(info, good)

    def test_default_label(self):
        self.assertIn(SPANISH["labels"]["note"], self.only_block(self.page(note()), "note"))

    def test_own_label_replaces_the_default(self):
        block = self.only_block(self.page(note(label="Estado")), "note")
        self.assertIn("Estado", block)
        self.assertNotIn(SPANISH["labels"]["note"], block)


class SectionTest(PageTest):
    def section(self, *blocks, **fields):
        return {"type": "section", "title": "Método", "blocks": list(blocks), **fields}

    def test_section_title_is_h2_and_subsections_are_h3(self):
        html = self.page(self.section(note(title="Early stopping"), cards({"title": "Datos"})))
        block = self.only_block(html, "section")
        self.assertIn("<h2>Método</h2>", block)
        self.assertIn("<h3>Early stopping</h3>", block)
        self.assertIn("<h3>Datos</h3>", block)

    def test_subsections_are_not_top_level_blocks(self):
        html = self.page(self.section(note(), cards({"title": "Datos"})))
        self.assertEqual(blocks_of(html, "note"), [])
        self.assertEqual(blocks_of(html, "cards"), [])

    def test_subsection_lead_is_shown(self):
        html = self.page(self.section(note(title="Paciencia", lead="50 iteraciones")))
        self.assertIn("50 iteraciones", self.only_block(html, "section"))

    def test_section_label_and_lead(self):
        block = self.only_block(self.page(self.section(note(), label="Método", lead="Mismos datos")), "section")
        self.assertIn("Método", block)
        self.assertIn("Mismos datos", block)

    def test_default_label(self):
        block = self.only_block(self.page(self.section(note())), "section")
        self.assertIn(SPANISH["labels"]["section"], block)


class SmallSampleTest(PageTest):
    def test_small_sample_warns_inside_the_block(self):
        block = self.only_block(self.page(table_with_sample(12)), "table")
        self.assertIn(small_sample(12, "usuarios"), block)

    def test_small_sample_creates_a_caveats_block(self):
        block = self.only_block(self.page(table_with_sample(12)), "caveats")
        self.assertIn(small_sample(12, "usuarios"), block)

    def test_small_sample_joins_the_existing_caveats(self):
        html = self.page(table_with_sample(5, "semillas"), caveats("Una sola partición."))
        block = self.only_block(html, "caveats")
        self.assertIn("Una sola partición.", block)
        self.assertIn(small_sample(5, "semillas"), block)

    def test_one_line_per_small_sample(self):
        html = self.page(table_with_sample(5, "semillas"), table_with_sample(8, "días"))
        block = self.only_block(html, "caveats")
        self.assertIn(small_sample(5, "semillas"), block)
        self.assertIn(small_sample(8, "días"), block)

    def test_small_sample_inside_a_section(self):
        html = self.page({"type": "section", "blocks": [table_with_sample(3, "clientes")]})
        self.assertIn(small_sample(3, "clientes"), self.only_block(html, "section"))
        self.assertIn(small_sample(3, "clientes"), self.only_block(html, "caveats"))

    def test_thirty_is_enough(self):
        html = self.page(table_with_sample(30))
        self.assertNotIn(small_sample(30, "usuarios"), html)
        self.assertEqual(blocks_of(html, "caveats"), [])

    def test_large_sample_leaves_caveats_alone(self):
        block = self.only_block(self.page(table_with_sample(500), caveats("Una sola partición.")), "caveats")
        self.assertNotIn(small_sample(500, "usuarios"), block)

    def test_english_warning(self):
        html = self.page(table_with_sample(5, "seeds"), lang="en")
        self.assertIn(small_sample(5, "seeds", ENGLISH), self.only_block(html, "table"))

    def test_small_sample_in_the_header_figures(self):
        figures = {**kpi(1, 2, "higher"), "sample": {"n": 5, "what": "semillas"}}
        html = self.page(figures)
        self.assertEqual(html.count(small_sample(5, "semillas")), 2)

    def test_small_sample_joins_caveats_inside_a_section(self):
        section = {"type": "section", "blocks": [caveats("Una sola partición.")]}
        html = self.page(section, table_with_sample(3, "clientes"))
        self.assertEqual(html.count('data-block="caveats"'), 1)
        self.assertIn(small_sample(3, "clientes"), html)


class DetailTest(PageTest):
    def test_detail_wraps_the_body_in_a_disclosure(self):
        block = self.only_block(self.page(note(title="Paciencia", detail=True)), "note")
        self.assertRegex(block, r"<details[^>]*><summary>Ver el detalle</summary>.*Todo en orden\..*</details>")

    def test_title_stays_outside_the_disclosure(self):
        block = self.only_block(self.page(note(title="Paciencia", detail=True)), "note")
        self.assertLess(block.index("<h2>Paciencia</h2>"), block.index("<details"))

    def test_without_detail_there_is_no_disclosure(self):
        self.assertNotIn("<details", self.only_block(self.page(note()), "note"))

    def test_detail_on_a_section_hides_its_subsections(self):
        html = self.page({"type": "section", "detail": True, "blocks": [note(title="Paciencia")]})
        hidden = r"<details[^>]*><summary>Ver el detalle</summary>.*<h3>Paciencia</h3>"
        self.assertRegex(self.only_block(html, "section"), hidden)

    def test_english_summary(self):
        block = self.only_block(self.page(note(detail=True), lang="en"), "note")
        self.assertIn(f"<summary>{ENGLISH['detail']}</summary>", block)


class EscapingTest(PageTest):
    def assertEscaped(self, *blocks, **fields):
        html = self.page(*blocks, **fields)
        self.assertNotIn(MARKUP, html)
        self.assertIn(ESCAPED, html)

    def test_card_title(self):
        self.assertEscaped(cards({"title": MARKUP}))

    def test_card_text(self):
        self.assertEscaped(cards({"title": "Datos", "text": MARKUP}))

    def test_card_chip(self):
        self.assertEscaped(cards({"title": "Datos", "chips": [MARKUP]}))

    def test_note_text(self):
        self.assertEscaped(note(text=MARKUP))

    def test_block_label_title_and_lead(self):
        for field in ("label", "title", "lead"):
            with self.subTest(field=field):
                self.assertEscaped(note(**{field: MARKUP}))

    def test_section_title_and_subsection_title(self):
        self.assertEscaped({"type": "section", "title": MARKUP, "blocks": [note()]})
        self.assertEscaped({"type": "section", "blocks": [note(title=MARKUP)]})

    def test_sample_description(self):
        self.assertEscaped(table_with_sample(4, MARKUP))

    def test_decision_and_reason(self):
        self.assertEscaped({"type": "decisions", "items": [{"decision": MARKUP}]})
        self.assertEscaped({"type": "decisions", "items": [{"decision": "x", "why": MARKUP}]})

    def test_caveats_and_next_steps(self):
        self.assertEscaped(caveats(MARKUP))
        self.assertEscaped({"type": "next", "items": [MARKUP]})

    def test_kpi_label_and_note(self):
        self.assertEscaped({"type": "kpi-delta", "items": [{"label": MARKUP, "before": 1, "after": 2}]})
        self.assertEscaped({"type": "kpi-delta", "items": [{"label": "F1", "before": 1, "after": 2, "note": MARKUP}]})

    def test_project_name(self):
        self.assertEscaped(project=MARKUP)


class DecisionsTest(PageTest):
    def test_each_status_has_its_symbol_and_word(self):
        for status, symbol in (("chosen", "✓"), ("discarded", "✕"), ("pending", "≈")):
            with self.subTest(status=status):
                block = self.only_block(self.page(decision(status)), "decisions")
                self.assertIn(symbol, block)
                self.assertIn(SPANISH["decisions"][status], block)

    def test_chosen_is_the_default(self):
        block = self.only_block(self.page(decision()), "decisions")
        self.assertIn("✓", block)
        self.assertIn(SPANISH["decisions"]["chosen"], block)

    def test_reason_is_shown(self):
        html = self.page({"type": "decisions", "items": [{"decision": "x", "why": "Mejor F1"}]})
        block = self.only_block(html, "decisions")
        self.assertIn("Mejor F1", block)

    def test_english_words(self):
        block = self.only_block(self.page(decision("discarded"), lang="en"), "decisions")
        self.assertIn(ENGLISH["decisions"]["discarded"], block)


class KpiVerdictTest(PageTest):
    def verdicts_in(self, html, text=SPANISH):
        return [word for word in ("better", "worse", "same") if f"· {text['kpi'][word]}" in html]

    def test_higher_is_better_and_goes_up(self):
        self.assertEqual(self.verdicts_in(self.page(kpi(0.81, 0.86, "higher"))), ["better"])

    def test_higher_is_better_and_goes_down(self):
        self.assertEqual(self.verdicts_in(self.page(kpi(0.86, 0.81, "higher"))), ["worse"])

    def test_lower_is_better_and_goes_down(self):
        self.assertEqual(self.verdicts_in(self.page(kpi(0.41, 0.35, "lower"))), ["better"])

    def test_lower_is_better_and_goes_up(self):
        self.assertEqual(self.verdicts_in(self.page(kpi(41, 58, "lower"))), ["worse"])

    def test_no_change_is_same(self):
        for better in ("higher", "lower", None):
            with self.subTest(better=better):
                self.assertEqual(self.verdicts_in(self.page(kpi(0.5, 0.5, better))), ["same"])

    def test_without_direction_there_is_no_verdict(self):
        self.assertEqual(self.verdicts_in(self.page(kpi(0.81, 0.86))), [])

    def test_english_verdict(self):
        html = self.page(kpi(0.81, 0.86, "higher"), lang="en")
        self.assertEqual(self.verdicts_in(html, ENGLISH), ["better"])


class KpiTargetTest(PageTest):
    def figure(self, **item):
        return {"type": "kpi-delta", "items": [{"label": "Contacto completo", "unit": "%", **item}]}

    def test_single_figure_has_no_before(self):
        html = self.page(self.figure(value=98.9))
        self.assertIn('<div class="v">98,9\u00a0%</div>', html)
        self.assertNotIn(SPANISH["kpi"]["before"], html)

    def test_figure_that_meets_its_target(self):
        html = self.page(self.figure(value=98.9, target=90))
        self.assertIn("✓ " + SPANISH["kpi"]["meets"].format(target="90\u00a0%"), html)

    def test_figure_that_misses_its_target(self):
        html = self.page(self.figure(value=84.2, target=90))
        self.assertIn("✕ " + SPANISH["kpi"]["misses"].format(target="90\u00a0%"), html)

    def test_margin_that_crosses_the_target_is_unsure(self):
        html = self.page(self.figure(value=95.7, target=95, range=[78, 99.2]))
        self.assertIn("≈ " + SPANISH["kpi"]["unsure"].format(target="95\u00a0%"), html)

    def test_margin_is_written_out(self):
        html = self.page(self.figure(value=95.7, range=[79, 99.2]))
        self.assertIn(SPANISH["kpi"]["range"].format(low="79,0", high="99,2\u00a0%"), html)

    def test_margin_above_the_target_still_meets_it(self):
        html = self.page(self.figure(value=98.9, target=95, range=[97.8, 99.5]))
        self.assertIn("✓ " + SPANISH["kpi"]["meets"].format(target="95\u00a0%"), html)

    def test_target_follows_the_decimals_of_the_figure(self):
        html = self.page(self.figure(value=0.807, target=0.8, decimals=3, unit=""))
        self.assertIn("✓ " + SPANISH["kpi"]["meets"].format(target="0,800"), html)

    def test_lower_is_better_target(self):
        html = self.page(self.figure(value=120, target=200, better="lower", unit="ms"))
        self.assertIn("✓ " + SPANISH["kpi"]["meets"].format(target="200\u00a0ms"), html)

    def test_change_and_target_together(self):
        html = self.page(self.figure(before=88.7, after=96, target=90, better="higher"))
        self.assertIn(SPANISH["kpi"]["before"], html)
        self.assertIn("✓ " + SPANISH["kpi"]["meets"].format(target="90\u00a0%"), html)

    def test_english_verdict(self):
        html = self.page(self.figure(value=98.9, target=90), lang="en")
        self.assertIn("✓ " + ENGLISH["kpi"]["meets"].format(target="90%"), html)

def matrix(*rows, **fields):
    columns = [{"label": "R1", "note": "PDF"}, {"label": "R2"}]
    rows = rows or ({"label": "Lector A", "cells": ["pass", "fail"]},)
    return {"type": "matrix", "columns": columns, "rows": list(rows), **fields}


class MatrixTest(PageTest):
    def block(self, *rows, lang="es", **fields):
        return self.only_block(self.page(matrix(*rows, **fields), lang=lang), "matrix")

    def test_each_cell_has_symbol_and_word(self):
        block = self.block({"label": "Lector A", "cells": ["pass", "doubt"]}, {"label": "Lector B", "cells": ["fail", "na"]})
        for state, symbol in (("pass", "✓"), ("doubt", "≈"), ("fail", "✕"), ("na", "·")):
            word = SPANISH["states"][state]
            self.assertRegex(block, rf'title="R[12]: {word}">{symbol}</span>')

    def test_legend_only_explains_the_states_in_use(self):
        legend = self.block().split('class="fams"')[0]
        self.assertIn(SPANISH["states"]["pass"], legend)
        self.assertIn(SPANISH["states"]["fail"], legend)
        self.assertNotIn(SPANISH["states"]["doubt"], legend)

    def test_column_notes_go_in_the_legend(self):
        self.assertIn("<b>R1</b> PDF", self.block())

    def test_groups_get_a_title_with_their_count(self):
        rows = [
            {"label": "Lector A", "cells": ["pass", "fail"], "group": "PDF"},
            {"label": "Lector B", "cells": ["pass", "pass"], "group": "PDF"},
            {"label": "OCR", "cells": ["na", "doubt"], "group": "Imagen"},
        ]
        block = self.block(*rows)
        self.assertIn('<span class="fam">PDF · 2</span>', block)
        self.assertIn('<span class="fam">Imagen · 1</span>', block)

    def test_tags_and_highlight(self):
        block = self.block({"label": "Lector A", "cells": ["pass", "fail"], "tags": ["licencia"], "highlight": True})
        self.assertIn('<span class="mname strong">Lector A<span class="tag">licencia</span></span>', block)

    def test_english_words(self):
        self.assertIn(ENGLISH["states"]["fail"], self.block(lang="en"))

    def test_texts_are_escaped(self):
        row = {"label": MARKUP, "cells": ["pass", "fail"], "tags": [MARKUP], "group": MARKUP}
        html = self.page(matrix(row))
        self.assertNotIn(MARKUP, html)

class StepsTest(PageTest):
    def block(self, *items, lang="es"):
        return self.only_block(self.page({"type": "steps", "items": list(items)}, lang=lang), "steps")

    def test_step_shows_all_its_parts(self):
        item = {"kicker": "Ronda 1", "title": "Probar lectores", "fact": "93 casos", "result": "3 candidatos", "status": "pass"}
        block = self.block(item)
        for text in ("Ronda 1", "<h3>Probar lectores</h3>", "93 casos", SPANISH["steps"]["result"], "3 candidatos"):
            self.assertIn(text, block)
        self.assertIn("✓", block)
        self.assertIn(SPANISH["steps"]["pass"], block)

    def test_step_with_only_a_title(self):
        block = self.block({"title": "Probar lectores"})
        self.assertNotIn("<dl>", block)
        self.assertNotIn('class="status', block)

    def test_each_status_has_its_symbol_and_word(self):
        for state, symbol in (("pass", "✓"), ("doubt", "≈"), ("fail", "✕"), ("na", "·")):
            with self.subTest(state=state):
                block = self.block({"title": "Paso", "status": state})
                self.assertIn(f'<span class="s">{symbol}</span>{SPANISH["steps"][state]}', block)

    def test_a_status_can_carry_its_own_word(self):
        block = self.block({"title": "Paso", "status": {"status": "fail", "text": "descartado"}})
        self.assertIn('<span class="s">✕</span>descartado', block)
        self.assertNotIn(SPANISH["steps"]["fail"], block)

    def test_a_status_object_without_a_word_keeps_the_default(self):
        block = self.block({"title": "Paso", "status": {"status": "doubt"}})
        self.assertIn(f'<span class="s">≈</span>{SPANISH["steps"]["doubt"]}', block)

    def test_the_word_of_a_status_is_escaped(self):
        block = self.block({"title": "Paso", "status": {"status": "fail", "text": MARKUP}})
        self.assertNotIn(MARKUP, block)

    def test_current_step_is_marked(self):
        block = self.block({"title": "Uno"}, {"title": "Dos", "current": True})
        self.assertEqual(block.count('<li class="current">'), 1)
        self.assertEqual(block.count("<li"), 2)

    def test_english_words(self):
        block = self.block({"title": "Run", "result": "3 left", "status": "na"}, lang="en")
        self.assertIn(ENGLISH["steps"]["result"], block)
        self.assertIn(ENGLISH["steps"]["na"], block)

    def test_texts_are_escaped(self):
        html = self.page({"type": "steps", "items": [{"kicker": MARKUP, "title": MARKUP, "fact": MARKUP, "result": MARKUP}]})
        self.assertNotIn(MARKUP, html)
        self.assertEqual(html.count(ESCAPED), 4)

class ChecksTest(PageTest):
    def block(self, *items, lang="es"):
        return self.only_block(self.page({"type": "checks", "items": list(items)}, lang=lang), "checks")

    def test_pass_is_the_default_status(self):
        block = self.block({"check": "Texto idéntico en 845 de 845"})
        self.assertIn(f'<span class="s">✓</span>{SPANISH["checks"]["pass"]}', block)

    def test_summary_counts_each_status_in_use(self):
        items = [{"check": "a"}, {"check": "b"}, {"check": "c", "status": "fail"}, {"check": "d", "status": "na"}]
        tally = self.block(*items).split('<ul class="checks">')[0]
        self.assertIn(SPANISH["checks"]["count"]["pass"].format(n=2), tally)
        self.assertIn(SPANISH["checks"]["count"]["fail"].format(n=1), tally)
        self.assertIn(SPANISH["checks"]["count"]["na"].format(n=1), tally)
        self.assertNotIn("≈", tally)

    def test_evidence_goes_under_the_check(self):
        block = self.block({"check": "Nada baja", "evidence": "1068 pares comparados"})
        self.assertLess(block.index("Nada baja"), block.index("1068 pares comparados"))

    def test_every_check_is_listed(self):
        block = self.block({"check": "a"}, {"check": "b", "status": "doubt"})
        self.assertEqual(block.count("<li>"), 2)
        self.assertIn(f'<span class="s">≈</span>{SPANISH["checks"]["doubt"]}', block)

    def test_english_words(self):
        block = self.block({"check": "a", "status": "fail"}, lang="en")
        self.assertIn(ENGLISH["checks"]["count"]["fail"].format(n=1), block)

    def test_texts_are_escaped(self):
        html = self.page({"type": "checks", "items": [{"check": MARKUP, "evidence": MARKUP}]})
        self.assertNotIn(MARKUP, html)
        self.assertEqual(html.count(ESCAPED), 2)

class CodeTest(PageTest):
    def block(self, text="print(1)", lang="es", **fields):
        return self.only_block(self.page({"type": "code", "text": text, **fields}, lang=lang), "code")

    def test_text_is_kept_line_by_line(self):
        self.assertIn("<pre>def f():\n    return 1</pre>", self.block("def f():\n    return 1"))

    def test_copy_button(self):
        block = self.block()
        self.assertIn("data-copy", block)
        self.assertIn(SPANISH["code"]["copy"], block)
        self.assertIn(f'data-done="{SPANISH["code"]["copied"]}"', block)

    def test_file_name_replaces_the_kind(self):
        block = self.block(file="scripts/page.py")
        self.assertIn("<code>scripts/page.py</code>", block)
        self.assertNotIn(f'<span>{SPANISH["code"]["code"]}</span>', block)

    def test_kind_names_the_box(self):
        self.assertIn(f'<span>{SPANISH["code"]["console"]}</span>', self.block(kind="console"))

    def test_diff_marks_added_and_removed_lines(self):
        diff = "--- a/x.py\n+++ b/x.py\n@@ -1 +1 @@\n-old\n+new\n same"
        block = self.block(diff, kind="diff")
        self.assertIn('<span class="del">-old</span>', block)
        self.assertIn('<span class="add">+new</span>', block)
        self.assertIn('<span class="hunk">@@ -1 +1 @@</span>', block)
        self.assertNotIn('<span class="add">+++', block)
        self.assertNotIn('<span class="del">---', block)

    def test_plus_signs_are_plain_outside_a_diff(self):
        self.assertNotIn('class="add"', self.block("+1"))

    def test_detail_folds_it(self):
        self.assertIn("<details", self.block(detail=True))

    def test_code_is_escaped(self):
        for kind in ("code", "diff"):
            with self.subTest(kind=kind):
                block = self.block("+" + MARKUP, kind=kind, file=MARKUP)
                self.assertNotIn(MARKUP, block)
                self.assertEqual(block.count(ESCAPED), 2)

class TableToolsTest(PageTest):
    def table(self, lang="es", **fields):
        columns = [{"key": "tool", "label": "Herramienta"}, {"key": "hit", "label": "Acierto", "unit": "%"}, {"key": "ok", "label": "Meta"}]
        rows = [
            {"tool": "Lector A", "hit": 97.2, "ok": {"status": "pass"}},
            {"tool": "Lector B", "hit": None, "ok": {"status": "fail", "text": "falta medir"}},
        ]
        block = {"type": "table", "columns": columns, "rows": rows, **fields}
        return self.only_block(self.page(block, lang=lang), "table")

    def test_plain_table_has_no_tools(self):
        block = self.table()
        self.assertNotIn("<button", block)
        self.assertNotIn("data-v=", block)
        self.assertNotIn('class="tools"', block)

    def test_sortable_headers_are_buttons(self):
        block = self.table(sortable=True)
        self.assertIn('<table class="data sort">', block)
        self.assertIn('<th><button type="button">Herramienta</button></th>', block)
        self.assertIn('<th class="n"><button type="button">Acierto</button></th>', block)

    def test_cells_carry_their_raw_value_to_sort_by(self):
        block = self.table(sortable=True)
        self.assertIn('<td data-v="Lector A">Lector A</td>', block)
        self.assertIn('<td class="n" data-v="97.2">97,2\u00a0%</td>', block)
        self.assertIn('<td class="n" data-v="">—</td>', block)

    def test_status_cells_sort_from_pass_to_fail(self):
        block = self.table(sortable=True)
        self.assertRegex(block, r'<td data-v="0"><span class="status good">')
        self.assertRegex(block, r'<td data-v="2"><span class="status bad">')

    def test_status_cell_has_symbol_and_word(self):
        block = self.table()
        self.assertIn(f'<span class="s">✓</span>{SPANISH["states"]["pass"]}', block)
        self.assertIn('<span class="s">✕</span>falta medir', block)

    def test_search_box_counts_the_rows(self):
        block = self.table(search=True)
        self.assertIn(f'placeholder="{SPANISH["table"]["search"]}"', block)
        self.assertIn(SPANISH["table"]["count"].format(n=2, m=2), block)
        self.assertIn('data-text="{n} de 2 filas"', block)

    def test_english_search(self):
        self.assertIn(ENGLISH["table"]["count"].format(n=2, m=2), self.table(lang="en", search=True))

    def test_status_text_is_escaped(self):
        columns = [{"key": "ok", "label": "Meta"}]
        block = {"type": "table", "sortable": True, "columns": columns, "rows": [{"ok": {"status": "pass", "text": MARKUP}}, {"ok": MARKUP}]}
        html = self.page(block)
        self.assertNotIn(MARKUP, html)

class ViewsTest(PageTest):
    def views(self, **fields):
        first = {"type": "table", "title": "Solo PDF", "columns": [{"key": "a", "label": "A"}], "rows": [{"a": 1}]}
        second = {"type": "table", "columns": [{"key": "a", "label": "A"}], "rows": [{"a": 2}], "sample": {"n": 4, "what": "casos"}}
        views = [{"label": "PDF", "block": first}, {"label": "Imagen", "block": second}]
        return {"type": "views", "by": "Tipo", "views": views, **fields}

    def test_one_pill_per_view_and_the_first_is_pressed(self):
        block = self.only_block(self.page(self.views()), "views")
        self.assertIn('<span class="lab">Tipo</span>', block)
        self.assertIn('<button type="button" aria-pressed="true">PDF</button>', block)
        self.assertIn('<button type="button" aria-pressed="false">Imagen</button>', block)

    def test_only_the_first_view_is_visible(self):
        block = self.only_block(self.page(self.views()), "views")
        self.assertEqual(block.count('<div class="view">'), 1)
        self.assertEqual(block.count('<div class="view" hidden>'), 1)

    def test_each_view_renders_its_block_with_its_title(self):
        block = self.only_block(self.page(self.views()), "views")
        self.assertIn("<h3>Solo PDF</h3>", block)
        self.assertEqual(block.count('<table class="data">'), 2)

    def test_views_inside_a_section_get_a_frame(self):
        html = self.page({"type": "section", "blocks": [self.views()]})
        self.assertIn('<div class="sub frame" data-block="views">', html)

    def test_small_sample_inside_a_view_reaches_the_caveats(self):
        html = self.page(self.views())
        self.assertIn(small_sample(4, "casos"), self.only_block(html, "caveats"))

    def test_labels_are_escaped(self):
        block = self.views(by=MARKUP)
        block["views"][0]["label"] = MARKUP
        self.assertNotIn(MARKUP, self.page(block))

class TocTest(PageTest):
    def links(self, html):
        found = re.search(r'<nav class="toc"[^>]*>(.*?)</nav>', html, re.DOTALL)
        return re.findall(r'<a href="#(s-\d+)">([^<]*)</a>', found.group(1)) if found else []

    def test_short_reports_have_no_index(self):
        self.assertEqual(self.links(self.page(note(), note(), note())), [])

    def test_index_links_to_every_section_in_order(self):
        html = self.page(note(label="Método"), note(), caveats("Una sola partición."), {"type": "next", "items": ["Probar"]})
        expected = [
            ("s-1", "1 · Método"),
            ("s-2", "2 · " + SPANISH["labels"]["note"]),
            ("s-3", "3 · " + SPANISH["labels"]["caveats"]),
            ("s-4", "4 · " + SPANISH["labels"]["next"]),
        ]
        self.assertEqual(self.links(html), expected)
        for anchor, _ in expected:
            self.assertEqual(html.count(f'id="{anchor}"'), 1)

    def test_header_figures_are_not_in_the_index(self):
        html = self.page(kpi(1, 2), note(), note(), note(), note())
        self.assertEqual(len(self.links(html)), 4)

    def test_labels_are_escaped(self):
        html = self.page(note(label=MARKUP), note(), note(), note())
        self.assertNotIn(MARKUP, html)


def framed_chart(**fields):
    chart = {"type": "chart", "chart": "bar", "x": {"values": ["a"]}, "series": [{"name": "s", "values": [1]}]}
    return {**chart, **fields}


class FrameTest(PageTest):
    def test_charts_and_tables_in_a_section_get_a_frame(self):
        table = {"type": "table", "columns": [{"key": "a", "label": "A"}], "rows": [{"a": 1}]}
        html = self.page({"type": "section", "blocks": [framed_chart(), table, note()]})
        self.assertIn('<div class="sub frame" data-block="chart">', html)
        self.assertIn('<div class="sub frame" data-block="table">', html)
        self.assertIn('<div class="sub" data-block="note">', html)

    def test_frame_title_tags_and_description(self):
        chart = framed_chart(title="F1 por learning rate", tags=["validación", "5 semillas"], lead="Media de 5.")
        html = self.page({"type": "section", "blocks": [chart]})
        self.assertIn("<h3>F1 por learning rate</h3>", html)
        self.assertIn('<span class="chip">validación</span><span class="chip">5 semillas</span>', html)
        self.assertIn('<p class="lead">Media de 5.</p>', html)

    def test_caption_and_source_go_under_the_chart(self):
        html = self.page(framed_chart(caption="Barras desde 0.", source="runs/sweep.csv"))
        block = self.only_block(html, "chart")
        self.assertLess(block.index('class="chart"'), block.index("Barras desde 0."))
        self.assertLess(block.index("runs/sweep.csv"), block.index("Ver los datos"))
        self.assertIn(f'{SPANISH["source"]}: <code>runs/sweep.csv</code>', block)

    def test_table_source(self):
        table = {"type": "table", "columns": [{"key": "a", "label": "A"}], "rows": [{"a": 1}], "source": "out.csv"}
        self.assertIn("<code>out.csv</code>", self.only_block(self.page(table), "table"))

    def test_frame_texts_are_escaped(self):
        html = self.page(framed_chart(tags=[MARKUP], caption=MARKUP, source=MARKUP))
        self.assertNotIn(MARKUP, html)
        self.assertEqual(html.count(ESCAPED), 3)


if __name__ == "__main__":
    unittest.main()
