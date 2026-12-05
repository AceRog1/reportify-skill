import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from validate import validate

CLI = ROOT / "scripts" / "reportify.py"
SPANISH = json.loads((ROOT / "i18n" / "es.json").read_text(encoding="utf-8"))
ENGLISH = json.loads((ROOT / "i18n" / "en.json").read_text(encoding="utf-8"))
EXAMPLE = json.loads((ROOT / "examples" / "ds-experiment.json").read_text(encoding="utf-8"))
NEW_BLOCKS = "matrix, steps, checks, code, views, custom"
TOP_LEVEL_BLOCKS = f"tldr, section, kpi-delta, chart, table, {NEW_BLOCKS}, cards, note, decisions, caveats, next"
INNER_BLOCKS = f"kpi-delta, chart, table, {NEW_BLOCKS}, cards, note, decisions, caveats, next"
REPORT_KEYS = "$schema, project, slug, date, lang, kind, gaps, blocks"
CHART_KINDS = "line, bar, scatter, dots, hbar, before-after, heatmap"


def tldr(**fields):
    return {"type": "tldr", "headline": "El F1 sube de 0,81 a 0,86", **fields}


def report_with(*blocks, **fields):
    return {**fields, "blocks": [tldr(), *blocks]}


def kpis(**item):
    return {"type": "kpi-delta", "items": [{"label": "F1", "before": 0.81, "after": 0.86, **item}]}


def line_chart(values, x_values=("a", "b", "c"), kind="line"):
    return {"type": "chart", "chart": kind, "x": {"values": list(x_values)}, "series": [{"name": "F1", "values": values}]}


def scatter(values):
    return {"type": "chart", "chart": "scatter", "series": [{"name": "corridas", "values": values}]}


def table(columns, rows):
    return {"type": "table", "columns": [{"key": key, "label": key} for key in columns], "rows": rows}


def section(*blocks):
    return {"type": "section", "title": "Resultados", "blocks": list(blocks)}


def says(path, error, text=SPANISH, **values):
    return f"{path}: {text['errors'][error].format(**values)}"


def suggests(guess, text=SPANISH):
    return text["errors"]["did_you_mean"].format(guess=guess)


class ProblemAssertions(unittest.TestCase):
    def assertProblem(self, report, expected, text=SPANISH):
        problems = validate(report, text)
        self.assertTrue(any(problem.startswith(expected) for problem in problems), f"{expected!r} not in {problems}")

    def assertExactProblem(self, report, expected, text=SPANISH):
        self.assertIn(expected, validate(report, text))


class ValidReportTest(unittest.TestCase):
    def test_minimal_report_passes(self):
        self.assertEqual(validate({"blocks": [tldr()]}, SPANISH), [])

    def test_example_passes(self):
        self.assertEqual(validate(EXAMPLE, SPANISH), [])

    def test_every_block_type_passes(self):
        report = report_with(
            kpis(better="higher", unit="%", decimals=2, note="media"),
            section(
                {"type": "cards", "items": [{"title": "Datos", "text": "48 210 filas", "chips": ["tabular"]}]},
                {"type": "note", "tone": "good", "text": "Listo"},
            ),
            line_chart([1, None, 3]),
            scatter([[1, 2], [3, 4.5]]),
            table(["lr", "f1"], [{"lr": "0,05", "f1": 0.86}]),
            {"type": "decisions", "items": [{"decision": "Usar 0,05", "status": "pending", "why": "falta probar"}]},
            {"type": "caveats", "items": ["Una sola partición."]},
            {"type": "next", "items": ["Validación cruzada."], "detail": True},
            project="churn",
            date="2026-12-04",
            lang="es",
            kind="synthesis",
        )
        self.assertEqual(validate(report, SPANISH), [])


class ErrorTypesTest(ProblemAssertions):
    def test_missing_blocks(self):
        self.assertProblem({}, says("report", "required", key="blocks"))

    def test_missing_required_key(self):
        self.assertProblem({"blocks": [{"type": "tldr"}]}, says("blocks[0]", "required", key="headline"))

    def test_unknown_key_lists_valid_keys(self):
        expected = says("report", "unknown_key", key="xyz") + SPANISH["errors"]["valid_keys"].format(options=REPORT_KEYS)
        self.assertExactProblem({**report_with(), "xyz": 1}, expected)

    def test_quoted_number(self):
        expected = says("blocks[1].items[0].before", "type", expected="un número", got="texto")
        expected += SPANISH["errors"]["unquote"].format(value="0.81")
        self.assertExactProblem(report_with(kpis(before="0.81")), expected)

    def test_wrong_type_without_hint(self):
        expected = says("blocks[1].detail", "type", expected="true o false", got="texto")
        self.assertExactProblem(report_with({"type": "note", "text": "x", "detail": "sí"}), expected)

    def test_boolean_is_not_a_number(self):
        expected = says("blocks[1].items[0].after", "type", expected="un número", got="true o false")
        self.assertExactProblem(report_with(kpis(after=True)), expected)

    def test_fraction_is_not_an_integer(self):
        block = {**kpis(), "sample": {"n": 2.5, "what": "semillas"}}
        self.assertProblem(report_with(block), says("blocks[1].sample.n", "type", expected="un entero", got="un número"))

    def test_value_outside_enum(self):
        expected = says("blocks[1].tone", "enum", value="warning", options="info, good")
        self.assertProblem(report_with({"type": "note", "text": "x", "tone": "warning"}), expected)

    def test_block_that_is_not_an_object(self):
        self.assertExactProblem(report_with("una nota"), says("blocks[1]", "not_a_block"))

    def test_block_without_type(self):
        self.assertExactProblem(report_with({"text": "x"}), says("blocks[1]", "not_a_block"))

    def test_unknown_block_type(self):
        expected = says("blocks[1].type", "block_type", value="grafico", options=TOP_LEVEL_BLOCKS)
        self.assertProblem(report_with({"type": "grafico"}), expected)

    def test_too_few_items(self):
        self.assertExactProblem(report_with({"type": "kpi-delta", "items": []}), says("blocks[1].items", "min_items", n=1))

    def test_empty_report(self):
        self.assertExactProblem({"blocks": []}, says("blocks", "min_items", n=1))

    def test_too_many_tldr_lines(self):
        report = {"blocks": [tldr(lines=["uno", "dos", "tres", "cuatro"])]}
        self.assertExactProblem(report, says("blocks[0].lines", "max_items", n=3, count=4))

    def test_empty_text(self):
        self.assertExactProblem({"blocks": [tldr(headline="")]}, says("blocks[0].headline", "empty"))

    def test_decimals_out_of_range(self):
        self.assertExactProblem(report_with(kpis(decimals=7)), says("blocks[1].items[0].decimals", "range", min=0, max=6))

    def test_negative_sample(self):
        block = {**kpis(), "sample": {"n": -1, "what": "semillas"}}
        self.assertExactProblem(report_with(block), says("blocks[1].sample.n", "minimum", min=0))

    def test_date_with_wrong_format(self):
        self.assertExactProblem(report_with(date="04/12/2026"), says("date", "date", value="04/12/2026"))

    def test_date_that_does_not_exist(self):
        self.assertExactProblem(report_with(date="2026-02-30"), says("date", "date", value="2026-02-30"))

    def test_missing_tldr(self):
        self.assertExactProblem({"blocks": [{"type": "note", "text": "x"}]}, says("blocks", "tldr_missing"))

    def test_repeated_tldr(self):
        self.assertExactProblem(report_with({"type": "note", "text": "x"}, tldr()), says("blocks[2]", "tldr_repeated", n=2))

    def test_line_chart_without_x_values(self):
        block = {"type": "chart", "chart": "line", "series": [{"name": "F1", "values": [1, 2]}]}
        self.assertExactProblem(report_with(block), says("blocks[1]", "x_values_missing", kind="line"))

    def test_series_shorter_than_x_values(self):
        expected = says("blocks[1].series[0].values", "series_length", count=2, expected=3)
        self.assertExactProblem(report_with(line_chart([1, 2])), expected)

    def test_scatter_point_needs_two_numbers(self):
        self.assertExactProblem(report_with(scatter([[1, 2], [3]])), says("blocks[1].series[0].values[1]", "scatter_point"))

    def test_bar_value_cannot_be_a_list(self):
        expected = says("blocks[1].series[0].values[0]", "line_point", kind="bar")
        self.assertExactProblem(report_with(line_chart([[1, 2], 3, 4], kind="bar")), expected)

    def test_column_not_in_any_row(self):
        expected = says("blocks[1].columns[0].key", "column_unused", key="f1")
        self.assertExactProblem(report_with(table(["f1"], [{"lr": 0.05}])), expected)

    def test_paths_go_inside_sections(self):
        expected = says("blocks[1].blocks[0].items[0].before", "type", expected="un número", got="texto")
        self.assertProblem(report_with(section(kpis(before="alto"))), expected)

    def test_meaning_checks_go_inside_sections(self):
        expected = says("blocks[1].blocks[0].series[0].values[0]", "scatter_point")
        self.assertExactProblem(report_with(section(scatter([5]))), expected)


class SuggestionTest(ProblemAssertions):
    def test_misspelled_key(self):
        expected = says("blocks[1].items[0]", "unknown_key", key="befor") + suggests("before")
        self.assertExactProblem(report_with(kpis(befor=0.8)), expected)

    def test_misspelled_enum_value(self):
        block = {**line_chart([1, 2, 3]), "chart": "lines"}
        expected = says("blocks[1].chart", "enum", value="lines", options=CHART_KINDS) + suggests("line")
        self.assertExactProblem(report_with(block), expected)

    def test_misspelled_decision_status(self):
        block = {"type": "decisions", "items": [{"decision": "x", "status": "choosen"}]}
        expected = says("blocks[1].items[0].status", "enum", value="choosen", options="chosen, discarded, pending")
        self.assertExactProblem(report_with(block), expected + suggests("chosen"))

    def test_misspelled_block_type(self):
        expected = says("blocks[1].type", "block_type", value="tabla", options=TOP_LEVEL_BLOCKS) + suggests("table")
        self.assertExactProblem(report_with({"type": "tabla"}), expected)

    def test_misspelled_column_key(self):
        expected = says("blocks[1].columns[0].key", "column_unused", key="recal") + suggests("recall")
        self.assertExactProblem(report_with(table(["recal"], [{"recall": 0.8}])), expected)


class SectionContentTest(ProblemAssertions):
    def test_section_rejects_tldr(self):
        expected = says("blocks[1].blocks[0].type", "not_here", value="tldr", options=INNER_BLOCKS)
        self.assertExactProblem(report_with(section(tldr())), expected)

    def test_section_rejects_nested_section(self):
        inner = section({"type": "note", "text": "x"})
        expected = says("blocks[1].blocks[0].type", "not_here", value="section", options=INNER_BLOCKS)
        self.assertExactProblem(report_with(section(inner)), expected)

    def test_section_needs_blocks(self):
        self.assertExactProblem(report_with(section()), says("blocks[1].blocks", "min_items", n=1))


class EnglishMessagesTest(ProblemAssertions):
    def test_missing_key(self):
        expected = says("blocks[0]", "required", ENGLISH, key="headline")
        self.assertExactProblem({"lang": "en", "blocks": [{"type": "tldr"}]}, expected, ENGLISH)

    def test_suggestion(self):
        expected = says("blocks[1].items[0]", "unknown_key", ENGLISH, key="befor") + suggests("before", ENGLISH)
        self.assertExactProblem(report_with(kpis(befor=0.8), lang="en"), expected, ENGLISH)

    def test_type_names(self):
        expected = says("blocks[1].items[0].before", "type", ENGLISH, expected="a number", got="text")
        self.assertProblem(report_with(kpis(before="high"), lang="en"), expected, ENGLISH)


class NotAnObjectTest(ProblemAssertions):
    def test_list(self):
        self.assertEqual(validate([], SPANISH), [says("report", "type", expected="un objeto", got="una lista")])

    def test_string(self):
        self.assertEqual(validate("informe", SPANISH), [says("report", "type", expected="un objeto", got="texto")])

    def test_null(self):
        self.assertEqual(validate(None, SPANISH), [says("report", "type", expected="un objeto", got="null")])


class CliCase(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.output = self.folder / "out.html"

    def write(self, content):
        path = self.folder / "report.json"
        path.write_text(content if isinstance(content, str) else json.dumps(content), encoding="utf-8")
        return path

    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(CLI), *map(str, args)], capture_output=True, text=True)

    def render(self, content):
        return self.run_cli("render", self.write(content), "-o", self.output)


class CliTest(CliCase):
    def test_render_of_invalid_report_fails_without_html(self):
        result = self.render(report_with(kpis(before="0.81")))
        self.assertEqual(result.returncode, 1)
        self.assertFalse(self.output.exists())

    def test_render_writes_problems_to_stderr(self):
        path = self.folder / "report.json"
        result = self.render({"blocks": [{"type": "tldr"}, {"type": "tabla"}]})
        self.assertIn(SPANISH["cli"]["problems"].format(path=path, count=2), result.stderr)
        self.assertIn(says("blocks[0]", "required", key="headline"), result.stderr)
        self.assertIn(says("blocks[1].type", "block_type", value="tabla", options=TOP_LEVEL_BLOCKS), result.stderr)
        self.assertEqual(result.stdout, "")

    def test_check_of_invalid_report_fails(self):
        result = self.run_cli("check", self.write({"blocks": []}))
        self.assertEqual(result.returncode, 1)
        self.assertIn(says("blocks", "min_items", n=1), result.stderr)

    def test_check_of_valid_report_passes(self):
        path = self.write(report_with())
        result = self.run_cli("check", path)
        self.assertEqual(result.returncode, 0)
        self.assertIn(SPANISH["cli"]["valid"].format(path=path), result.stdout)

    def test_render_of_valid_report_writes_html(self):
        result = self.render(report_with())
        self.assertEqual(result.returncode, 0)
        self.assertIn("<h1>El F1 sube de 0,81 a 0,86</h1>", self.output.read_text(encoding="utf-8"))

    def test_english_report_gets_english_problems(self):
        path = self.folder / "report.json"
        result = self.render({"lang": "en", "blocks": [{"type": "tldr"}]})
        self.assertIn(ENGLISH["cli"]["problems"].format(path=path, count=1), result.stderr)
        self.assertIn(says("blocks[0]", "required", ENGLISH, key="headline"), result.stderr)

    def test_report_that_is_not_an_object(self):
        result = self.render("[1, 2]")
        self.assertEqual(result.returncode, 1)
        self.assertIn(says("report", "type", expected="un objeto", got="una lista"), result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertFalse(self.output.exists())

    def test_broken_json(self):
        result = self.render('{"blocks": [}')
        self.assertEqual(result.returncode, 1)
        self.assertIn("no es JSON válido (línea 1, columna 13)", result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertFalse(self.output.exists())



class ReviewCasesTest(ProblemAssertions):
    def test_decimals_must_be_a_whole_number(self):
        expected = says("blocks[1].items[0].decimals", "type", expected="un entero", got="un número")
        self.assertExactProblem(report_with(kpis(decimals=2.0)), expected)

    def test_schema_and_meaning_problems_come_together(self):
        report = report_with(line_chart([1, 2]), {"type": "note", "txt": "x"})
        problems = validate(report, SPANISH)
        self.assertTrue(any("txt" in problem for problem in problems))
        self.assertIn(says("blocks[1].series[0].values", "series_length", count=2, expected=3), problems)

    def test_table_cells_are_text_numbers_or_null(self):
        expected = says("blocks[1].rows[0].a", "type", expected="texto / un número / null / un objeto", got="true o false")
        self.assertExactProblem(report_with(table(["a"], [{"a": True}])), expected)

    def test_highlight_is_a_documented_row_flag(self):
        self.assertEqual(validate(report_with(table(["a"], [{"a": 1, "highlight": True}])), SPANISH), [])

    def test_header_figures_reject_fields_they_ignore(self):
        expected = says("blocks[1]", "hero_fields", fields="title, detail")
        self.assertExactProblem(report_with({**kpis(), "title": "Cifras", "detail": True}), expected)

    def test_later_figures_keep_their_title(self):
        self.assertEqual(validate(report_with(kpis(), {**kpis(), "title": "Más cifras"}), SPANISH), [])

    def test_scatter_rejects_x_values(self):
        chart = {**scatter([[1, 2]]), "x": {"values": ["a"]}}
        self.assertExactProblem(report_with(chart), says("blocks[1].x.values", "scatter_x_values"))

    def test_values_in_messages_are_written_as_json(self):
        expected = says("blocks[1].type", "block_type", value='["note"]', options=TOP_LEVEL_BLOCKS)
        self.assertProblem(report_with({"type": ["note"]}), expected)


class MatrixProblemsTest(ProblemAssertions):
    def matrix(self, cells):
        return {"type": "matrix", "columns": [{"label": "R1"}, {"label": "R2"}], "rows": [{"label": "A", "cells": cells}]}

    def test_matrix_passes(self):
        self.assertEqual(validate(report_with(self.matrix(["pass", "na"])), SPANISH), [])

    def test_one_cell_per_column(self):
        expected = says("blocks[1].rows[0].cells", "row_length", count=1, expected=2)
        self.assertExactProblem(report_with(self.matrix(["pass"])), expected)

    def test_unknown_state(self):
        expected = says("blocks[1].rows[0].cells[1]", "enum", value="ok", options="pass, doubt, fail, na")
        self.assertProblem(report_with(self.matrix(["pass", "ok"])), expected)


class ViewsProblemsTest(ProblemAssertions):
    def views(self, *blocks):
        return {"type": "views", "views": [{"label": f"vista {i}", "block": block} for i, block in enumerate(blocks)]}

    def test_views_pass(self):
        block = self.views(table(["a"], [{"a": 1}]), line_chart([1, 2, 3]))
        self.assertEqual(validate(report_with(block), SPANISH), [])

    def test_views_need_at_least_two(self):
        block = self.views(table(["a"], [{"a": 1}]))
        self.assertExactProblem(report_with(block), says("blocks[1].views", "min_items", n=2))

    def test_views_only_hold_charts_tables_and_matrices(self):
        block = self.views({"type": "note", "text": "x"}, table(["a"], [{"a": 1}]))
        expected = says("blocks[1].views[0].block.type", "not_here", value="note", options="chart, table, matrix, custom")
        self.assertExactProblem(report_with(block), expected)

    def test_meaning_checks_go_inside_views(self):
        block = self.views(line_chart([1, 2]), table(["a"], [{"a": 1}]))
        expected = says("blocks[1].views[0].block.series[0].values", "series_length", count=2, expected=3)
        self.assertExactProblem(report_with(block), expected)

    def test_meaning_checks_go_inside_views_in_sections(self):
        block = section(self.views(scatter([5]), table(["a"], [{"a": 1}])))
        expected = says("blocks[1].blocks[0].views[0].block.series[0].values[0]", "scatter_point")
        self.assertExactProblem(report_with(block), expected)


class StepStatusTest(ProblemAssertions):
    def steps(self, status):
        return report_with({"type": "steps", "items": [{"title": "Probar lectores", "status": status}]})

    def test_a_state_or_a_state_with_its_word_passes(self):
        for status in ("fail", {"status": "fail"}, {"status": "fail", "text": "descartado"}):
            with self.subTest(status=status):
                self.assertEqual(validate(self.steps(status), SPANISH), [])

    def test_a_word_alone_is_not_a_state(self):
        expected = says("blocks[1].items[0].status", "enum", value="descartado", options="pass, doubt, fail, na")
        self.assertExactProblem(self.steps("descartado"), expected)

    def test_the_state_inside_is_checked(self):
        expected = says("blocks[1].items[0].status.status", "enum", value="descartado", options="pass, doubt, fail, na")
        self.assertExactProblem(self.steps({"status": "descartado"}), expected)

    def test_the_word_needs_its_state(self):
        expected = says("blocks[1].items[0].status", "required", key="status")
        self.assertExactProblem(self.steps({"text": "descartado"}), expected)


class TableCellTest(ProblemAssertions):
    def test_status_cell_passes(self):
        rows = [{"a": {"status": "doubt", "text": "92 %"}}, {"a": {"status": "na"}}]
        self.assertEqual(validate(report_with({**table(["a"], rows), "sortable": True, "search": True}), SPANISH), [])

    def test_status_cell_needs_its_status(self):
        expected = says("blocks[1].rows[0].a", "required", key="status")
        self.assertExactProblem(report_with(table(["a"], [{"a": {"text": "92 %"}}])), expected)

    def test_status_cell_with_unknown_state(self):
        expected = says("blocks[1].rows[0].a.status", "enum", value="ok", options="pass, doubt, fail, na")
        self.assertProblem(report_with(table(["a"], [{"a": {"status": "ok"}}])), expected)


class FigureTest(ProblemAssertions):
    def figure(self, **item):
        return {"type": "kpi-delta", "items": [{"label": "F1", **item}]}

    def test_value_alone_passes(self):
        self.assertEqual(validate(report_with(self.figure(value=0.86, target=0.85)), SPANISH), [])

    def test_figure_without_numbers(self):
        self.assertExactProblem(report_with(self.figure()), says("blocks[1].items[0]", "kpi_figure"))

    def test_before_without_after(self):
        self.assertExactProblem(report_with(self.figure(before=0.81)), says("blocks[1].items[0]", "kpi_figure"))

    def test_margin_must_contain_the_figure(self):
        expected = says("blocks[1].items[0].range", "range_order", low=97, high=99, value=0.86)
        self.assertExactProblem(report_with(self.figure(value=0.86, range=[97, 99])), expected)

    def test_value_and_change_together(self):
        block = self.figure(value=0.86, before=0.81, after=0.86)
        self.assertExactProblem(report_with(block), says("blocks[1].items[0]", "kpi_figure"))


class CliEdgeCasesTest(CliCase):
    def test_missing_file_is_reported_without_traceback(self):
        result = self.run_cli("check", self.folder / "missing.json")
        self.assertEqual(result.returncode, 1)
        self.assertNotIn("Traceback", result.stderr)

    def test_infinite_and_nan_numbers_are_refused(self):
        for literal in ("1e400", "NaN", "Infinity"):
            result = self.render('{"blocks": [{"type": "tldr", "headline": "x"}, ' + f'{{"type": "kpi-delta", "items": [{{"label": "a", "before": {literal}, "after": 1}}]}}]}}')
            self.assertEqual(result.returncode, 1, literal)
            self.assertNotIn("Traceback", result.stderr, literal)
            self.assertFalse(self.output.exists(), literal)

    def test_check_does_not_talk_about_html(self):
        result = self.run_cli("check", self.write(report_with(kpis(before="0.81"))))
        self.assertNotIn(SPANISH["cli"]["not_written"], result.stderr)

    def test_huge_numbers_render(self):
        result = self.render(report_with(kpis(before=1e30, after=1e22, decimals=6)))
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
