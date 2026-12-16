"""Render the final HTML maps and print-quality figures from shared NTA measures."""
from bisect import bisect_right
from html import escape
import json
from pathlib import Path
from string import Template

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MultipleLocator, StrMethodFormatter
import pandas as pd


INK = "#182c2c"
MUTED = "#526765"
PAPER = "#fbfaf5"
RULE = "#d9e0db"
TEAL = "#176963"
GOLD = "#a75038"
PRESERVATION = "#24656b"
NEW = "#bc6c4d"
STUY = "MN0601"
INCOME = "mean_household_income"
RENT = "rent_burden_pct"
SEVERE = "severe_rent_burden_pct"
PROVISION = "affordable_units_per_1000_residential"
HPD_PERIOD = "2014–Jun. 2026"
ACS_SOURCE = "U.S. Census Bureau, 2020–24 ACS 5-year estimates"
HPD_SOURCE = "NYC HPD, Affordable Housing Production by Building"
PLUTO_SOURCE = "NYC Planning, PLUTO 26v2"
TEALS = ["#e1eee6", "#b8d9ca", "#78b7a7", "#39887f", "#145953"]
OCHRES = ["#f9edcf", "#ead1a0", "#d4ab66", "#b77b3f", "#804726"]
METRICS = {
    INCOME: {
        "title": "Mean household income", "unit": "2024 dollars per household",
        "breaks": [100_000, 150_000, 200_000, 300_000],
        "labels": ["Below $100k", "$100k to < $150k", "$150k to < $200k", "$200k to < $300k", "$300k or more"],
        "colors": TEALS,
    },
    RENT: {
        "title": "Rent burden", "unit": "% of eligible renters",
        "breaks": [40, 45, 50, 55],
        "labels": ["Below 40%", "40% to < 45%", "45% to < 50%", "50% to < 55%", "55% or more"],
        "colors": OCHRES,
        "definition": "Share of renters with a computable ratio spending at least 30% of household income on gross rent.",
    },
    SEVERE: {
        "title": "Severe rent burden", "unit": "% of eligible renters",
        "breaks": [20, 24, 28, 32],
        "labels": ["Below 20%", "20% to < 24%", "24% to < 28%", "28% to < 32%", "32% or more"],
        "colors": OCHRES,
        "definition": "Share of renters with a computable ratio spending at least 50% of household income on gross rent.",
    },
    PROVISION: {
        "title": "HPD affordable units per 1,000", "unit": "HPD units per 1,000 PLUTO residential units",
        "breaks": [25, 50, 100, 200],
        "labels": ["Above 0 to < 25", "25 to < 50", "50 to < 100", "100 to < 200", "200 or more"],
        "colors": TEALS,
        "definition": "Cumulative HPD counted units through June 2026 divided by residential units in PLUTO 26v2, multiplied by 1,000.",
        "zero": True,
    },
}


def classification(value, metric):
    if pd.isna(value):
        return "url(#missing)"
    if metric.get("zero") and value == 0:
        return "#ffffff"
    return metric["colors"][bisect_right(metric["breaks"], value)]


def display(value, kind):
    if pd.isna(value):
        return "Unavailable"
    if kind == INCOME:
        return f"${value:,.0f}"
    if kind in (RENT, SEVERE):
        return f"{value:.1f}%"
    if kind == PROVISION:
        return f"{value:,.1f}"
    return f"{value:,.0f}"


def svg_projection(bounds):
    """Fit projected state-plane coordinates into a north-up SVG viewport."""
    west, south, east, north = bounds
    scale = 540 / (north - south)
    left = 335 - (east - west) * scale / 2

    def project(x, y):
        return left + (x - west) * scale, 34 + (north - y) * scale

    return project


def svg_path(geometry, project):
    polygons = geometry.geoms if geometry.geom_type == "MultiPolygon" else [geometry]
    return " ".join(
        "M" + "L".join(f"{x:.2f},{y:.2f}" for x, y in (project(*p) for p in ring.coords)) + "Z"
        for polygon in polygons
        for ring in [polygon.exterior, *polygon.interiors]
    )


def neighborhood_layers(nta, project, metric_keys):
    paths = []
    details = {}
    for code, row in nta.set_index("NTA2020").iterrows():
        geom = svg_path(row.geometry.simplify(20, preserve_topology=True), project)
        name = row["NTAName"]
        active = metric_keys[0]
        color = classification(row[active], METRICS[active])
        paths.append(
            f'<path class="neighborhood" tabindex="0" role="button" data-code="{code}" '
            f'aria-label="{escape(name)}, {display(row[active], active)}" '
            f'fill="{color}" d="{geom}"/>'
        )
        details[code] = {
            "name": name,
            "colors": {key: classification(row[key], METRICS[key]) for key in metric_keys},
            "values": {key: display(row[key], key) for key in metric_keys},
            "units": int(row["affordable_units"]),
            "stock": display(row["total_residential_units"], "count"),
            "renters": display(row["total_renter_households"], "count"),
        }
    return "".join(paths), details


def building_layer(buildings, project):
    marks, details = [], []
    columns = [
        "Project Name", "year", "Reporting Construction Type", "NTA2020",
        "All Counted Units", "geometry",
    ]
    ordered = buildings.sort_values("Reporting Construction Type", ascending=False)
    for index, (name, year, kind, code, units, point) in enumerate(
        ordered[columns].itertuples(index=False, name=None)
    ):
        x, y = project(point.x, point.y)
        if kind == "Preservation":
            position = f'<circle cx="{x:.2f}" cy="{y:.2f}" r="2.4"'
            css = "preservation"
        else:
            position = f'<rect x="{x - 2.65:.2f}" y="{y - 2.65:.2f}" width="5.3" height="5.3"'
            css = "construction"
        marks.append(f'{position} class="building {css}" data-building="{index}"/>')
        details.append({
            "name": name.strip(), "year": int(year), "kind": kind, "code": code, "units": int(units),
        })
    return "".join(marks), details


def render_map(nta, buildings, destination, historical=False):
    project = svg_projection(nta.total_bounds)
    keys = [INCOME] if historical else [RENT, SEVERE, PROVISION]
    paths, neighborhoods = neighborhood_layers(nta, project, keys)
    points, building_info = building_layer(buildings, project) if historical else ("", [])
    if historical:
        number = 1
        title = "Where Manhattan’s affordable housing projects began"
        caption = (
            "Project starts are mapped by building over neighborhood mean household income. "
            "Use the timeline to see when units were counted and whether they were preserved or newly constructed."
        )
        method = (
            "Fixed, rounded dollar breaks highlight income contrasts and keep the same scale in every year. "
            "Income is the 2020–24 ACS estimate throughout."
        )
        controls = '''
          <fieldset><legend>HPD project start year</legend>
            <div class="timeline">
              <button type="button" id="play" aria-label="Play timeline">Play</button>
              <input type="range" id="year" aria-label="HPD project start year">
              <output id="year-value" for="year"></output>
            </div>
            <label for="period" class="sr-only">Timeline mode</label>
            <select id="period">
              <option value="through">Cumulative through selected year</option>
              <option value="only">Selected year only</option>
            </select>
            <p class="status" id="timeline-count" aria-live="polite"></p>
          </fieldset>'''
        sources = f"{ACS_SOURCE} (B19025, B11001) · {HPD_SOURCE} · NYC Planning, 2020 NTA boundaries"
    else:
        number = 2
        title = "Rent burden and affordable housing provision"
        caption = (
            "Switch between renter cost burden and historical HPD provision to compare their geography "
            "across Manhattan neighborhoods."
        )
        method = (
            "Fixed, rounded breaks are tailored to each measure’s range to reveal neighborhood differences. "
            "Read the legend after switching measures."
        )
        options = "".join(f'<option value="{key}">{METRICS[key]["title"]}</option>' for key in keys)
        controls = f'''
          <fieldset><legend>Map measure</legend>
            <label for="metric" class="sr-only">Map measure</label>
            <select id="metric">{options}</select>
            <p class="status" id="definition"></p>
          </fieldset>'''
        sources = f"{ACS_SOURCE} (B25070) · {HPD_SOURCE} · {PLUTO_SOURCE} · NYC Planning, 2020 NTA boundaries"
    config = {
        "metrics": {key: METRICS[key] for key in keys},
        "neighborhoods": neighborhoods,
        "buildings": building_info,
        "historical": historical,
        "initialMetric": keys[0],
    }
    # Prevent any source label from being interpreted as inline HTML.
    config_text = json.dumps(config, ensure_ascii=False, allow_nan=False).replace("<", r"\u003c")
    template = Template(Path(__file__).with_name("map_template.html").read_text(encoding="utf-8"))
    destination.write_text(template.substitute(
        title=escape(title), figure=number, caption=escape(caption), sources=escape(sources),
        method=escape(method), controls=controls, paths=paths, points=points, config=config_text,
        preservation=PRESERVATION, construction=NEW,
    ), encoding="utf-8")


def figure(width, height, number, title, subtitle):
    fig = plt.figure(figsize=(width, height), facecolor=PAPER)
    fig.text(.075, .95, f"FIGURE {number:02d}", fontsize=9, weight="bold", color=TEAL, va="top")
    fig.text(.075, .904, title, fontsize=23, color=INK, fontfamily="DejaVu Serif", va="top")
    fig.text(.075, .823, subtitle, fontsize=10, color=MUTED, va="top")
    return fig


def finish(fig, destination, caption, sources):
    fig.text(.075, .106, caption, fontsize=9, color=INK, va="top", linespacing=1.45)
    fig.text(.075, .045, sources, fontsize=8, color=MUTED, va="top")
    fig.savefig(destination, dpi=240, facecolor=PAPER)
    plt.close(fig)


def style_axis(ax, grid="y"):
    ax.set_facecolor(PAPER)
    ax.set_axisbelow(True)
    ax.grid(axis=grid, color=RULE, lw=.75)
    ax.spines[["left", "top", "right"]].set_visible(False)
    ax.spines["bottom"].set_color(RULE)
    ax.tick_params(length=0, labelsize=9, colors=MUTED, pad=7)
    ax.xaxis.label.set_color(INK)
    ax.yaxis.label.set_color(INK)


def scatter(ax, data, x, y, xscale=1):
    """Draw equal-weight NTA points and identify the Stuyvesant Town observation."""
    sample = data.dropna(subset=[x, y]).set_index("NTA2020")
    ordinary = sample.drop(index=STUY)
    ax.scatter(ordinary[x] / xscale, ordinary[y], s=38, color=TEAL,
               edgecolor=PAPER, linewidth=.7, zorder=3)
    row = sample.loc[STUY]
    pt = row[x] / xscale, row[y]
    ax.scatter(*pt, s=63, color=GOLD, marker="D", edgecolor=PAPER, linewidth=.8, zorder=4)
    return sample, pt


def annotate(ax, name, pt, offset):
    ax.annotate(
        name, xy=pt, xytext=offset, textcoords="offset points",
        fontsize=8.5, color=INK, va="center",
        arrowprops={"arrowstyle": "-", "color": MUTED, "lw": .7, "shrinkA": 4, "shrinkB": 5},
    )


def income_figure(nta, destination):
    fig = figure(
        11.8, 6.6, 3, "Lower-income neighborhoods show greater housing need",
        "Mean household income and two housing measures for the same Manhattan neighborhoods",
    )
    axes = fig.subplots(1, 2)
    fig.subplots_adjust(left=.095, right=.955, bottom=.24, top=.70, wspace=.30)
    for ax, metric, title in zip(
        axes, (PROVISION, RENT), ("HPD provision", "Rent burden"), strict=True,
    ):
        style_axis(ax)
        sample, pt = scatter(ax, nta, INCOME, metric, xscale=1000)
        r = sample[INCOME].corr(sample[metric])
        without = sample.drop(STUY)
        sensitivity = without[INCOME].corr(without[metric])
        ax.set_title(f"{title}  ·  Pearson r = {r:+.2f} (n = {len(sample)})", loc="left",
                     fontsize=11, color=INK, weight="bold", pad=10)
        ax.set_xlim(55, 530)
        ax.xaxis.set_major_locator(MultipleLocator(100))
        ax.xaxis.set_major_formatter(StrMethodFormatter("${x:,.0f}k"))
        ax.set_xlabel("Mean household income (2024 dollars)", labelpad=9, fontsize=10)
        if metric == PROVISION:
            ax.set(ylim=(0, 490), ylabel="HPD affordable units per 1,000 residential units")
            ax.yaxis.set_major_locator(MultipleLocator(100))
            ax.yaxis.set_label_coords(-.09, .5)
            annotate(ax, f"Stuyvesant Town\nr = {sensitivity:+.2f} without it", pt, (25, -8))
        else:
            ax.set(ylim=(0, 65), ylabel="Renters spending ≥30% of income on gross rent")
            ax.yaxis.set_major_locator(MultipleLocator(15))
            ax.yaxis.set_major_formatter(StrMethodFormatter("{x:.0f}%"))
            ax.yaxis.set_label_coords(-.11, .5)
            annotate(ax, "Stuyvesant Town", pt, (26, -22))
    finish(
        fig, destination,
        "Each dot is one NTA. The highlighted diamond is Stuyvesant Town–Peter Cooper Village. "
        "HPD starts cover 2014 through June 2026.",
        f"Sources  {ACS_SOURCE} (B19025, B11001, B25070) · NYC HPD · {PLUTO_SOURCE}",
    )


def production_figure(nta, destination):
    top = nta.nlargest(10, "affordable_units").iloc[::-1]
    total = nta["affordable_units"].sum()
    share = nta["Preservation"].sum() / total
    stuy_preservation = nta.loc[nta["NTA2020"].eq(STUY), "Preservation"].item()
    fig = figure(
        11.8, 7.5, 4, "Preservation dominates Manhattan’s HPD unit totals",
        f"Ten neighborhoods with the most HPD counted units, {HPD_PERIOD}",
    )
    ax = fig.add_axes([.31, .20, .61, .54])
    style_axis(ax, grid="x")
    names = top["NTAName"].replace({"Stuyvesant Town-Peter Cooper Village": "Stuyvesant Town–\nPeter Cooper Village"})
    ax.barh(names, top["Preservation"], color=PRESERVATION, height=.66, label="Preservation")
    ax.barh(names, top["New Construction"], left=top["Preservation"], color=NEW,
            height=.66, label="New construction")
    for y, units in enumerate(top["affordable_units"]):
        ax.text(units + 110, y, f"{units:,.0f}", va="center", fontsize=9, color=INK)
    ax.set_xlim(0, 9100)
    ax.xaxis.set_major_locator(MultipleLocator(2000))
    ax.xaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
    ax.set_xlabel("HPD counted affordable units", fontsize=10, labelpad=9)
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1.015), ncols=2, frameon=False,
              borderaxespad=0, labelcolor=INK, handlelength=1.3, fontsize=9)
    finish(
        fig, destination,
        f"Preservation accounted for {share:.1%} of all {total:,.0f} spatially matched HPD units. "
        f"Stuyvesant Town accounts for {stuy_preservation:,.0f} preservation units.",
        "Sources  NYC HPD, Affordable Housing Production by Building · NYC Planning, 2020 NTA boundaries",
    )


def need_figure(nta, destination):
    fig = figure(
        9.8, 7.1, 5, "Rent burden and HPD provision align unevenly",
        "2020–24 renter cost burden alongside HPD project starts from 2014 through June 2026",
    )
    ax = fig.add_axes([.13, .235, .80, .50])
    style_axis(ax)
    sample, pt = scatter(ax, nta, RENT, PROVISION)
    without = sample.drop(STUY)
    r = sample[RENT].corr(sample[PROVISION])
    sensitivity = without[RENT].corr(without[PROVISION])
    ax.set_title(f"Pearson r = {r:+.2f} (n = {len(sample)})  ·  {sensitivity:+.2f} without Stuyvesant Town",
                 loc="left", fontsize=11, color=INK, weight="bold", pad=12)
    ax.set(xlim=(30, 64), ylim=(0, 490),
           xlabel="Renters spending ≥30% of household income on gross rent",
           ylabel="HPD affordable units per 1,000 residential units")
    ax.xaxis.labelpad = 10
    ax.yaxis.labelpad = 10
    ax.xaxis.set_major_locator(MultipleLocator(5))
    ax.xaxis.set_major_formatter(StrMethodFormatter("{x:.0f}%"))
    ax.yaxis.set_major_locator(MultipleLocator(100))
    for axis, key in [(ax.axvline, RENT), (ax.axhline, PROVISION)]:
        axis(sample[key].median(), color=MUTED, lw=.9, linestyle=(0, (3, 4)), zorder=1)
    annotate(ax, "Stuyvesant Town", pt, (22, 0))
    for code, name, offset in [
        ("MN1101", "East Harlem (South)", (-91, 19)),
        ("MN1201", "Washington Heights (South)", (-124, -26)),
    ]:
        row = sample.loc[code]
        annotate(ax, name, (row[RENT], row[PROVISION]), offset)
    finish(
        fig, destination,
        "Each mark is one NTA. The diamond identifies Stuyvesant Town. Dashed lines mark NTA medians.",
        f"Sources  {ACS_SOURCE} (B25070) · NYC HPD · {PLUTO_SOURCE}",
    )


def export_collection(nta, buildings, directory):
    directory.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.family": "DejaVu Sans", "text.usetex": False, "text.parse_math": False})
    render_map(nta, buildings, directory / "map_income_hpd_buildings.html", historical=True)
    render_map(nta, buildings, directory / "map_housing_need_and_provision.html")
    income_figure(nta, directory / "income_housing_outcomes.png")
    production_figure(nta, directory / "hpd_units_by_neighborhood_and_type.png")
    need_figure(nta, directory / "rent_burden_vs_hpd_provision.png")
    print(f"Exported five figures to {directory.name}/.")
