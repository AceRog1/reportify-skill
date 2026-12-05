import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from plots import Scale
from test_blocks import ENGLISH, ESCAPED, MARKUP, SPANISH, PageTest
from test_validate import ProblemAssertions, report_with, says
from validate import validate


def dots(*rows, **fields):
    rows = rows or ({"label": "A", "value": 97.2},)
    return {"type": "chart", "chart": "dots", "rows": list(rows), **fields}


def hbar(*rows, **fields):
    rows = rows or ({"label": "A", "value": 19},)
    return {"type": "chart", "chart": "hbar", "rows": list(rows), **fields}


def before_after(*rows, **fields):
    rows = rows or ({"label": "todos", "before": 88.7, "after": 96.0},)
    return {"type": "chart", "chart": "before-after", "rows": list(rows), **fields}


def heatmap(*rows, **fields):
    rows = rows or ({"label": "Nombre", "values": [100, 92]},)
    return {"type": "chart", "chart": "heatmap", "columns": ["A", "B"], "rows": list(rows), **fields}


class ScaleTest(unittest.TestCase):
    def test_bounds_are_round_and_cover_the_numbers(self):
        scale = Scale([84, 97.2, 99.2, 90])
        self.assertEqual((scale.low, scale.high), (80, 100))
        self.assertEqual(scale.ticks(), [80, 85, 90, 95, 100])

    def test_small_numbers_keep_their_steps(self):
        self.assertEqual(Scale([0.81, 0.86]).ticks(), [0.81, 0.82, 0.83, 0.84, 0.85, 0.86])

    def test_positions_are_percentages_of_the_axis(self):
        scale = Scale([80, 100])
        self.assertEqual(scale.at(90), "--x:50.00%")
        self.assertEqual(scale.between(85, 95), "--x:25.00%;--w:50.00%")

    def test_a_single_number_still_has_an_axis(self):
        scale = Scale([5])
        self.assertLess(scale.low, scale.high)


class DotsTest(PageTest):
    def chart(self, *rows, lang="es", **fields):
        return self.only_block(self.page(dots(*rows, **fields), lang=lang), "chart")

    def test_one_row_per_option_with_its_value(self):
        block = self.chart({"label": "A", "value": 97.2}, {"label": "B", "value": 89.2}, unit="%")
        self.assertEqual(block.count('class="dot '), 2)
        self.assertIn('<div class="pval">97,2 %</div>', block)

    def test_target_line_is_labelled(self):
        block = self.chart(unit="%", target=90)
        self.assertIn(SPANISH["plot"]["target"].format(value="90 %"), block)
        self.assertIn('class="line"', block)

    def test_target_label_follows_the_decimals_of_the_chart(self):
        block = self.chart({"label": "A", "value": 0.807}, target=0.8, decimals=3)
        self.assertIn(SPANISH["plot"]["target"].format(value="0,800"), block)

    def test_verdict_goes_before_the_name(self):
        rows = [
            {"label": "seguro", "value": 97, "range": [94, 99]},
            {"label": "justo", "value": 92, "range": [89, 95]},
            {"label": "corto", "value": 84, "range": [79, 88]},
        ]
        block = self.chart(*rows, target=90)
        for symbol, name in (("✓", "seguro"), ("≈", "justo"), ("✕", "corto")):
            self.assertRegex(block, rf"{symbol}</span> {name}</div>")

    def test_lower_is_better_flips_the_verdict(self):
        block = self.chart({"label": "rápido", "value": 2}, target=5, better="lower")
        self.assertRegex(block, r"✓</span> rápido")

    def test_without_target_there_is_no_verdict(self):
        block = self.chart()
        self.assertNotIn("✓", block)
        self.assertNotIn('class="line"', block)

    def test_range_draws_the_margin(self):
        block = self.chart({"label": "A", "value": 97, "range": [94, 99]})
        self.assertIn('class="span "', block)
        self.assertIn(SPANISH["plot"]["range"], block)

    def test_roles_are_explained_in_the_legend(self):
        block = self.chart({"label": "A", "value": 1, "role": "main"}, {"label": "B", "value": 2})
        self.assertIn('class="dot main"', block)
        self.assertIn(SPANISH["plot"]["main"], block)
        self.assertIn(SPANISH["plot"]["other"], block)
        self.assertNotIn(SPANISH["plot"]["backup"], block)

    def test_data_table_has_the_same_figures(self):
        block = self.chart({"label": "A", "value": 97.2, "range": [94.4, 98.6], "note": "0,25 s"}, target=90)
        table = block.split('<details class="data">')[1]
        for text in ("97,2", "94,4", "98,6", "0,25 s", SPANISH["states"]["pass"]):
            self.assertIn(text, table)

    def test_english_words(self):
        block = self.chart({"label": "A", "value": 97, "range": [94, 99]}, target=90, lang="en")
        self.assertIn(ENGLISH["plot"]["target"].format(value="90"), block)
        self.assertIn(ENGLISH["plot"]["range"], block)

    def test_texts_are_escaped(self):
        block = self.chart({"label": MARKUP, "value": 1, "note": MARKUP})
        self.assertNotIn(MARKUP, block)
        self.assertEqual(block.count(ESCAPED), 4)


class HbarTest(PageTest):
    def chart(self, *rows, **fields):
        return self.only_block(self.page(hbar(*rows, **fields)), "chart")

    def test_bars_start_at_zero(self):
        block = self.chart({"label": "A", "value": 5}, {"label": "B", "value": 10})
        self.assertIn('style="--x:0.00%;--w:50.00%"', block)
        self.assertIn('style="--x:0.00%;--w:100.00%"', block)

    def test_value_is_written_next_to_the_bar(self):
        self.assertIn('<div class="pval">19\u00a0casos</div>', self.chart(unit="casos"))

    def test_role_colors_the_bar_and_the_legend(self):
        block = self.chart({"label": "A", "value": 19, "role": "main"}, {"label": "B", "value": 4, "role": "backup"})
        self.assertIn('class="bar main"', block)
        self.assertIn('class="bar backup"', block)
        self.assertIn(SPANISH["plot"]["backup"], block)

    def test_reference_line_with_its_label(self):
        block = self.chart(ref={"value": 12, "label": "mitad"})
        self.assertIn('class="line"', block)
        self.assertIn("mitad", block)

    def test_max_sets_the_scale(self):
        block = self.chart({"label": "A", "value": 10}, max=40)
        self.assertIn('style="--x:0.00%;--w:25.00%"', block)

    def test_data_table_has_the_same_figures(self):
        block = self.chart({"label": "causa 1", "value": 8})
        table = block.split('<details class="data">')[1]
        self.assertIn("causa 1", table)
        self.assertIn(">8<", table)


class BeforeAfterTest(PageTest):
    def chart(self, *rows, **fields):
        return self.only_block(self.page(before_after(*rows, **fields)), "chart")

    def test_two_points_joined_per_row(self):
        block = self.chart()
        self.assertEqual(block.count('class="dot hollow"'), 1)
        self.assertEqual(block.count('class="dot main"'), 1)
        self.assertEqual(block.count('class="span"'), 1)

    def test_both_figures_and_the_change_are_written(self):
        block = self.chart(unit="%", better="higher")
        self.assertIn("88,7\u00a0% → 96,0\u00a0%", block)
        self.assertIn("▲ +7,3\u00a0puntos · " + SPANISH["kpi"]["better"], block)

    def test_a_drop_is_marked_as_worse(self):
        block = self.chart({"label": "papel", "before": 95, "after": 91}, better="higher")
        self.assertIn("▼ \u22124 · " + SPANISH["kpi"]["worse"], block)

    def test_the_segment_goes_from_the_lower_to_the_higher_figure(self):
        block = self.chart({"label": "papel", "before": 100, "after": 80})
        self.assertIn('class="span" style="--x:0.00%;--w:100.00%"', block)

    def test_group_titles_appear_once(self):
        rows = [
            {"label": "todos", "before": 1, "after": 2, "group": "PDF"},
            {"label": "prueba", "before": 1, "after": 2, "group": "PDF"},
            {"label": "todos", "before": 1, "after": 2, "group": "Word"},
        ]
        block = self.chart(*rows)
        self.assertEqual(block.count('<div class="pgroup">PDF</div>'), 1)
        self.assertEqual(block.count('<div class="pgroup">Word</div>'), 1)

    def test_target_and_legend(self):
        block = self.chart(target=90)
        self.assertIn('class="line"', block)
        self.assertIn(SPANISH["plot"]["before"], block)
        self.assertIn(SPANISH["plot"]["after"], block)


class HeatmapTest(PageTest):
    def chart(self, *rows, **fields):
        return self.only_block(self.page(heatmap(*rows, **fields)), "chart")

    def test_one_cell_per_row_and_column(self):
        block = self.chart({"label": "Nombre", "values": [100, 92]}, {"label": "Edad", "values": [97, 81]})
        grid = block.split("<tbody>")[1].split("</tbody>")[0]
        self.assertEqual(grid.count("<td"), 4)
        self.assertIn(">92</td>", grid)

    def test_cells_get_darker_by_bins(self):
        block = self.chart({"label": "Nombre", "values": [70, 95]}, bins=[80, 90])
        self.assertIn('style="--k:0%">70</td>', block)
        self.assertIn('style="--k:100%">95</td>', block)

    def test_higher_is_better_makes_low_values_darker(self):
        block = self.chart({"label": "Nombre", "values": [70, 95]}, bins=[80, 90], better="higher")
        self.assertIn('style="--k:100%">70</td>', block)
        self.assertIn('style="--k:0%">95</td>', block)

    def test_missing_value_is_hatched_and_explained(self):
        block = self.chart({"label": "Nombre", "values": [100, None]})
        self.assertIn('<td class="nd"', block)
        self.assertIn(SPANISH["plot"]["no_data"], block.split('<div class="heatwrap">')[0])

    def test_small_sample_dims_the_row(self):
        block = self.chart({"label": "Sexo", "values": [100, 100], "n": 4}, {"label": "Edad", "values": [90, 90], "n": 300})
        self.assertEqual(block.count('<tr class="dim">'), 1)
        self.assertIn("n = 4", block)
        self.assertIn(SPANISH["plot"]["few"].format(n=30), block)

    def test_legend_shows_the_ramp_ends(self):
        block = self.chart(bins=[80, 90, 95], unit="%")
        self.assertIn("&lt; 80\u00a0%", block)
        self.assertIn("≥ 95\u00a0%", block)
        self.assertEqual(block.split('class="ramp">')[1].split("</span>")[0].count("<i "), 4)

    def test_long_column_names_go_vertical(self):
        short = self.chart()
        long = self.only_block(self.page({**heatmap(), "columns": ["Lector con OCR", "B"]}), "chart")
        self.assertNotIn("heat tall", short)
        self.assertIn("heat tall", long)

    def test_data_table_has_the_same_figures(self):
        table = self.chart(unit="%").split('<details class="data">')[1]
        self.assertIn("100\u00a0%", table)
        self.assertIn("92\u00a0%", table)


class RowChartProblemsTest(ProblemAssertions):
    def test_heatmap_passes(self):
        chart = heatmap({"label": "Nombre", "values": [100, None], "n": 12}, bins=[80, 90], unit="%", better="higher")
        self.assertEqual(validate(report_with(chart), SPANISH), [])

    def test_heatmap_needs_columns(self):
        chart = {"type": "chart", "chart": "heatmap", "rows": [{"label": "Nombre", "values": [1]}]}
        self.assertExactProblem(report_with(chart), says("blocks[1]", "required", key="columns"))

    def test_heatmap_row_has_one_value_per_column(self):
        chart = heatmap({"label": "Nombre", "values": [100]})
        self.assertExactProblem(report_with(chart), says("blocks[1].rows[0].values", "row_length", count=1, expected=2))

    def test_bins_go_up(self):
        self.assertExactProblem(report_with(heatmap(bins=[90, 80])), says("blocks[1].bins", "bins_order"))

    def test_before_after_passes(self):
        chart = before_after({"label": "todos", "before": 88.7, "after": 96, "group": "PDF"}, target=90, unit="%", better="higher")
        self.assertEqual(validate(report_with(chart), SPANISH), [])

    def test_before_after_needs_both_figures(self):
        chart = before_after({"label": "todos", "before": 88.7})
        self.assertExactProblem(report_with(chart), says("blocks[1].rows[0]", "required", key="after"))

    def test_hbar_passes(self):
        chart = hbar({"label": "A", "value": 19, "role": "main"}, ref={"value": 12, "label": "mitad"}, max=24)
        self.assertEqual(validate(report_with(chart), SPANISH), [])

    def test_bars_cannot_be_negative(self):
        self.assertExactProblem(report_with(hbar({"label": "A", "value": -1})), says("blocks[1].rows[0].value", "bar_negative"))

    def test_max_below_a_value(self):
        chart = hbar({"label": "A", "value": 19}, max=10)
        self.assertExactProblem(report_with(chart), says("blocks[1].max", "max_too_low", max=10, top=19))

    def test_range_belongs_to_dots(self):
        chart = hbar({"label": "A", "value": 19, "range": [18, 20]})
        self.assertExactProblem(report_with(chart), says("blocks[1].rows[0].range", "unused_here", key="range", kind="hbar"))

    def test_dots_pass(self):
        chart = dots({"label": "A", "value": 97, "range": [94, 99], "role": "main", "note": "n = 251"}, target=90, unit="%")
        self.assertEqual(validate(report_with(chart), SPANISH), [])

    def test_row_chart_needs_rows(self):
        chart = {"type": "chart", "chart": "dots"}
        self.assertExactProblem(report_with(chart), says("blocks[1]", "required", key="rows"))

    def test_series_chart_needs_series(self):
        chart = {"type": "chart", "chart": "line", "x": {"values": ["a"]}}
        self.assertExactProblem(report_with(chart), says("blocks[1]", "required", key="series"))

    def test_row_needs_its_value(self):
        self.assertExactProblem(report_with(dots({"label": "A"})), says("blocks[1].rows[0]", "required", key="value"))

    def test_fields_of_another_kind_are_rejected(self):
        chart = {**dots(), "x": {"label": "eje"}}
        self.assertExactProblem(report_with(chart), says("blocks[1].x", "unused_here", key="x", kind="dots"))

    def test_rows_are_rejected_in_a_line_chart(self):
        chart = {"type": "chart", "chart": "line", "x": {"values": ["a"]}, "series": [{"name": "s", "values": [1]}], "rows": [{"label": "A", "value": 1}]}
        self.assertExactProblem(report_with(chart), says("blocks[1].rows", "unused_here", key="rows", kind="line"))

    def test_range_must_contain_the_value(self):
        chart = dots({"label": "A", "value": 80, "range": [94, 99]})
        self.assertExactProblem(report_with(chart), says("blocks[1].rows[0].range", "range_order", low=94, high=99, value=80))

    def test_range_takes_two_numbers(self):
        chart = dots({"label": "A", "value": 97, "range": [94]})
        self.assertExactProblem(report_with(chart), says("blocks[1].rows[0].range", "min_items", n=2))


if __name__ == "__main__":
    unittest.main()
