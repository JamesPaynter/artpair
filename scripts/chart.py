"""Draw the results chart and the first two demo figures from the files in results/.

python scripts/chart.py [--case results/2026-12-16] [--app-id 13330607] [--out demo]
python scripts/chart.py --arm "B: ..." B-eval.requote.json --arm "S: ..." S-eval.requote.json
                        [--common] --search P-eval.json --picked S-eval.requote.json
                        --slice B-eval.requote.json --app-id ID [--out demo]

Writes, all from result files and data/corpus.jsonl.gz:
  demo/chart.png          per run and arm: applications with an examiner reference in what
                          was sent, and with one proposed in the top three
  demo/1-one-request.png  the worked case: every patent sent in one request
  demo/2-split.png        the same application through the retriever's 40-patent slice
With --arm (stage 2 files), the chart compares arms by pairs that block the claim: every claim
element has a quote that checks out. Image 1 shows the 40 Savant chose out of the whole corpus
(--search, a P-eval.json) and the blocking pairs the picker made from them (--picked); image 2
the same for the embedding search's 40 (--slice), with the examiner's patents as context.
and prints, per run, which applications each arm found an examiner reference for.

matplotlib is needed here only. Nothing in obf/ imports it.
"""

import argparse
import gzip
import json
from dataclasses import dataclass
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

RESULTS = Path("results")
CORPUS = Path("data/corpus.jsonl.gz")
COLUMNS = 40
INK, MUTED, GRID = "#191919", "#666666", "#e4e4e4"
ARM_COLOUR = {"A": "#257de0", "B": "#f47230"}
ARM_NAME = {"A": "A: whole corpus, one request", "B": "B: top 40 by retrieval"}
SENT, NOT_SENT, PROPOSED, TRUTH = "#9dc8f7", "#efefef", "#1757ac", INK


@dataclass(frozen=True)
class Run:
    """One results folder holding both arms' eval files."""

    folder: Path
    arms: dict

    @property
    def date(self) -> str:
        return self.folder.name


def load_run(folder: Path) -> Run:
    """Both eval files of one results folder, keyed by condition."""
    arms = {}
    for condition in ("A", "B"):
        path = folder / f"{condition}-eval.json"
        if not path.exists():
            raise FileNotFoundError(f"{path} is missing")
        arms[condition] = json.loads(path.read_text(encoding="utf-8"))
    return Run(folder, arms)


def find_runs(root: Path = RESULTS) -> list[Run]:
    """Every dated folder under results/ that has both eval files, oldest first."""
    folders = sorted(p for p in root.iterdir() if p.is_dir())
    runs = [load_run(f) for f in folders if all((f / f"{c}-eval.json").exists() for c in "AB")]
    if not runs:
        raise SystemExit(f"No folder under {root} holds A-eval.json and B-eval.json")
    return runs


def corpus_numbers(path: Path = CORPUS) -> list[str]:
    """Patent numbers in packing order, which is numeric order (obf.pack.pack_subset)."""
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        numbers = [json.loads(line)["pn"] for line in stream if line.strip()]
    return sorted(numbers, key=int)


def sent_to_model(app: dict, corpus: list[str]) -> set[str]:
    """The patents in the request: the retrieved 40 for arm B, the whole corpus for arm A."""
    return set(app["retrieved"]) if "retrieved" in app else set(corpus)


def arm_counts(arm: dict, corpus: list[str]) -> tuple[int, int, int, int]:
    """Applications with an examiner reference sent, one proposed in the top three,
    the exact pair in the top three, and the number of applications."""
    apps = arm["apps"]
    sent = sum(bool(set(a["truth"]) & sent_to_model(a, corpus)) for a in apps)
    single = sum(a["single_hit@3"] for a in apps)
    pair = sum(a["pair_hit@3"] for a in apps)
    return sent, single, pair, len(apps)


def style(ax: plt.Axes) -> None:
    """Recessive axes: no box, light vertical grid, muted ticks."""
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(colors=MUTED, length=0, labelsize=9)
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def draw_panel(ax: plt.Axes, run: Run, corpus: list[str]) -> list[str]:
    """Grouped bars for one run. Returns the footnote lines for exact-pair hits."""
    measures = ["Examiner reference\nin what was sent", "Examiner reference proposed\nin the top three"]
    notes, height = [], 0.36
    for offset, condition in ((-height / 2 - 0.01, "A"), (height / 2 + 0.01, "B")):
        sent, single, pair, n = arm_counts(run.arms[condition], corpus)
        ys = [i + offset for i in range(len(measures))]
        ax.barh(ys, [sent, single], height=height, color=ARM_COLOUR[condition],
                label=ARM_NAME[condition])
        for y, value in zip(ys, [sent, single]):
            ax.text(value + 0.3, y, f"{value} of {n}", va="center", fontsize=9, color=INK)
        notes.append(f"{condition} {pair} of {n}")
    ax.set_yticks(range(len(measures)), measures, fontsize=9, color=INK)
    ax.invert_yaxis()
    ax.set_xlim(0, n + 4)
    ax.set_xlabel(f"Eval applications (of {n})", fontsize=9, color=MUTED)
    ax.set_title(f"Run of {run.date}", loc="left", fontsize=10, color=INK)
    style(ax)
    return notes


def chart(runs: list[Run], corpus: list[str], out: Path) -> None:
    """demo/chart.png: one panel per run, both arms side by side."""
    fig, axes = plt.subplots(1, len(runs), figsize=(4.6 * len(runs) + 1.8, 4.0), squeeze=False)
    notes = [draw_panel(ax, run, corpus) for ax, run in zip(axes[0], runs)]
    fig.suptitle("Does an examiner reference reach the model, and does the model propose it?",
                 x=0.01, ha="left", fontsize=11, color=INK)
    fig.legend(*axes[0][0].get_legend_handles_labels(), loc="upper left",
               bbox_to_anchor=(0.005, 0.92), ncol=2, frameon=False, fontsize=9)
    pairs = "; ".join(f"{run.date}: {', '.join(n)}" for run, n in zip(runs, notes))
    sources = ", ".join(f"{run.folder}/A-eval.json and B-eval.json" for run in runs)
    fig.text(0.01, 0.01, f"Exact examiner pair in the top three: {pairs}.\nSource: {sources}.",
             fontsize=7.5, color=MUTED, va="bottom")
    fig.tight_layout(rect=(0, 0.1, 1, 0.88))
    fig.savefig(out / "chart.png", dpi=200, facecolor="white")
    plt.close(fig)


def find_app(arm: dict, app_id: str) -> dict:
    """One application's record from an eval file."""
    for app in arm["apps"]:
        if app["app_id"] == app_id:
            return app
    raise SystemExit(f"Application {app_id} is not in the {arm['condition']} eval file")


def top_three(app: dict) -> list[dict]:
    """The ranked combinations that count: in context, no date violation, rank 1 to 3."""
    keep = [c for c in app["combinations"] if c["in_context"] and not c["date_violation"]]
    return [c for c in keep if c["rank"] <= 3]


def cell_xy(index: int) -> tuple[int, int]:
    """Grid position of the index-th patent: row-major, top row first."""
    return index % COLUMNS, -(index // COLUMNS)


def draw_grid(ax: plt.Axes, corpus: list[str], sent: set[str], proposed: set[str],
              truth: list[str]) -> None:
    """One square per patent, coloured by whether it was sent, proposed, or is the answer."""
    for index, pn in enumerate(corpus):
        colour = TRUTH if pn in truth else PROPOSED if pn in proposed else (
            SENT if pn in sent else NOT_SENT)
        x, y = cell_xy(index)
        ax.add_patch(Rectangle((x + 0.08, y + 0.08), 0.84, 0.84, color=colour, linewidth=0))
    rows = -(-len(corpus) // COLUMNS)
    ax.set_xlim(0, COLUMNS)
    ax.set_ylim(-rows + 1, 1)
    ax.set_aspect("equal")
    ax.set_anchor("W")
    ax.axis("off")


def label_truth(ax: plt.Axes, corpus: list[str], notes: dict[str, str]) -> None:
    """A level leader line from each examiner reference's square to its note at the right."""
    placed: list[float] = []
    for pn, note in sorted(notes.items(), key=lambda item: corpus.index(item[0])):
        x, y = cell_xy(corpus.index(pn))
        text_y = min([y + 0.5] + [p - 4 for p in placed])
        placed.append(text_y)
        ax.annotate(f"US{pn}\n{note}", xy=(x + 0.5, y + 0.5), xycoords="data",
                    xytext=(1.04, text_y), textcoords=("axes fraction", "data"),
                    fontsize=9, color=INK, va="center",
                    arrowprops={"arrowstyle": "-", "color": INK, "linewidth": 0.8,
                                "shrinkA": 0, "shrinkB": 2})


def legend(fig: plt.Figure, entries: list[tuple[str, str]]) -> None:
    """Squares and words under the grid, so colour never stands alone."""
    renderer, x = fig.canvas.get_renderer(), 0.04
    for colour, text in entries:
        fig.patches.append(Rectangle((x, 0.115), 0.014, 0.024, color=colour,
                                     transform=fig.transFigure, figure=fig))
        label = fig.text(x + 0.02, 0.127, text, fontsize=8.5, color=INK, va="center")
        width = label.get_window_extent(renderer).width / fig.bbox.width
        x += 0.02 + width + 0.025


def case_figure(title: str, lines: list[str], grid: dict, notes: dict[str, str],
                keys: list[tuple[str, str]], source: str, out: Path) -> None:
    """One worked-case figure: heading, the patent grid, notes on the two answers."""
    fig = plt.figure(figsize=(11, 6.6))
    fig.text(0.04, 0.95, title, fontsize=14, color=INK, weight="bold", va="top")
    fig.text(0.04, 0.895, "\n".join(lines), fontsize=9.5, color=INK, va="top", linespacing=1.5)
    ax = fig.add_axes((0.04, 0.17, 0.56, 0.58))
    draw_grid(ax, **grid)
    label_truth(ax, grid["corpus"], notes)
    legend(fig, keys)
    fig.text(0.04, 0.04, f"One square per patent, in patent-number order, as packed. "
             f"Source: {source}.", fontsize=7.5, color=MUTED)
    fig.savefig(out, dpi=200, facecolor="white")
    plt.close(fig)


def rank_note(app: dict, pn: str) -> str:
    """How the model's top three used one patent: the rank and the quote check, or not at all."""
    for combo in top_three(app):
        if pn in (combo["ref_a"], combo["ref_b"]):
            quotes = combo["element_map"]
            checked = sum(e["verified"] for e in quotes)
            return (f"examiner's reference, proposed at rank {combo['rank']},\n"
                    f"{checked} of {len(quotes)} quotes found in the patent text")
    return "examiner's reference, not proposed"


def application_line(app: dict) -> str:
    filed = app["filing_date"]
    return f"Application {app['app_id']}, filed {filed[:4]}-{filed[4:6]}-{filed[6:]}: {app['title']}."


def one_request(run: Run, app_id: str, corpus: list[str], out: Path) -> None:
    """demo/1-one-request.png: all patents sent, what came back."""
    app = find_app(run.arms["A"], app_id)
    usage = app["usage"]
    proposed = {pn for c in top_three(app) for pn in (c["ref_a"], c["ref_b"])}
    lines = [
        application_line(app),
        f"All {len(corpus):,} patents go to Savant in one request: "
        f"{usage['input_tokens']:,} input tokens as billed by the API "
        f"({usage['cached_tokens']:,} read from the prompt cache).",
        f"It took {app['seconds']:.0f} seconds and cost ${app['cost_usd']:.3f}.",
    ]
    keys = [(SENT, "sent"), (PROPOSED, "proposed in the top three"),
            (TRUTH, "examiner's reference")]
    case_figure("1  What was fed to Savant in one request", lines,
                {"corpus": corpus, "sent": sent_to_model(app, corpus), "proposed": proposed,
                 "truth": app["truth"]},
                {pn: rank_note(app, pn) for pn in app["truth"]}, keys,
                f"{run.folder}/A-eval.json", out / "1-one-request.png")


def split(run: Run, app_id: str, corpus: list[str], out: Path) -> None:
    """demo/2-split.png: the same application with only the retrieved 40 sent."""
    app, arm = find_app(run.arms["B"], app_id), run.arms["B"]["apps"]
    sent = set(app["retrieved"])
    proposed = {pn for c in top_three(app) for pn in (c["ref_a"], c["ref_b"])}
    any_sent = sum(bool(set(a["truth"]) & set(a["retrieved"])) for a in arm)
    both_sent = sum(set(a["truth"]) <= set(a["retrieved"]) for a in arm)
    held = sum(pn in sent for pn in app["truth"])
    lines = [
        application_line(app),
        f"An embedding retriever keeps the {len(sent)} patents closest to the claim; "
        f"only those are sent: {app['usage']['input_tokens']:,} input tokens billed.",
        f"{held} of the examiner's {len(app['truth'])} references are in the {len(sent)}, "
        f"so no answer from this request can name {'one' if held == 0 else 'the other'}.",
        f"Across the {len(arm)} eval applications the slice held at least one examiner "
        f"reference for {any_sent} and both for {both_sent}.",
    ]
    notes = {pn: rank_note(app, pn) + ("" if pn in sent else f",\nnot among the {len(sent)} sent")
             for pn in app["truth"]}
    keys = [(SENT, "sent"), (NOT_SENT, "not sent"), (PROPOSED, "proposed in the top three"),
            (TRUTH, "examiner's reference")]
    case_figure("2  The same input, split down to a retrieved slice", lines,
                {"corpus": corpus, "sent": sent, "proposed": proposed, "truth": app["truth"]},
                notes, keys, f"{run.folder}/B-eval.json", out / "2-split.png")


SLOT = {"S": "#257de0", "B": "#f47230", "A": "#00b894", "P": "#6a4ce2", "C": "#f2a600",
        "D": "#ee7fac"}


@dataclass(frozen=True)
class Arm:
    """One eval file under a label such as 'S: Savant's 40, then the picker'."""

    label: str
    path: Path
    apps: dict

    @property
    def key(self) -> str:
        return self.label.split(":")[0].strip()


def load_arm(label: str, path: Path) -> Arm:
    """Records with usage, keyed by app_id. A failed call has no usage and scores as a miss."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return Arm(label, Path(path), {a["app_id"]: a for a in data["apps"]})


def common(arms: list[Arm]) -> list[Arm]:
    """The same arms restricted to the applications present in every file."""
    shared = set.intersection(*(set(a.apps) for a in arms))
    return [Arm(a.label, a.path, {k: v for k, v in a.apps.items() if k in shared}) for a in arms]


def the_forty(app: dict, corpus: list[str]) -> list[str]:
    """What the final request read: the retrieved 40, Savant's top 40, or the whole corpus."""
    if "retrieved" in app:
        return list(app["retrieved"])
    if "ranked" in app:
        return list(app["ranked"][:40])
    return corpus


def reach(apps: list[dict], corpus: list[str]) -> tuple[int, int]:
    """Applications with both examiner references, and with at least one, in what was read."""
    sent = [(set(a["truth"]), set(the_forty(a, corpus))) for a in apps]
    return sum(t <= s for t, s in sent), sum(bool(t & s) for t, s in sent)


def checked(app: dict) -> list[dict]:
    """Pairs that went through stage 2 (obf.requote)."""
    return [c for c in app.get("combinations", []) if "verified_v2" in c]


def blocking(app: dict) -> list[dict]:
    """Pairs that block the claim: every element has a stage 2 quote that checks out."""
    return [c for c in checked(app) if c["verified_v2"]]


def block_counts(arm: Arm) -> tuple[int, int, int, int]:
    """Blocking pairs, pairs checked, applications with a blocking pair, applications."""
    apps = list(arm.apps.values())
    return (sum(len(blocking(a)) for a in apps), sum(len(checked(a)) for a in apps),
            sum(bool(blocking(a)) for a in apps), len(apps))


def block_chart(arms: list[Arm], out: Path) -> None:
    """demo/chart.png: per arm, the share of its pairs that block the claim, and the share of
    applications with at least one blocking pair."""
    measures = ["Pairs that block the claim", "Applications with at least\none pair that blocks it"]
    fig, ax = plt.subplots(figsize=(9, 1.6 + 0.9 * len(measures) * len(arms) ** 0.5))
    height = 0.8 / len(arms)
    for slot, arm in enumerate(arms):
        blocks, pairs, apps_with, n = block_counts(arm)
        shares = [100 * blocks / pairs if pairs else 0, 100 * apps_with / n if n else 0]
        labels = [f"{blocks} of {pairs} pairs", f"{apps_with} of {n} applications"]
        ys = [i - 0.4 + height * (slot + 0.5) for i in range(len(measures))]
        ax.barh(ys, shares, height=height * 0.92, color=SLOT.get(arm.key, MUTED), label=arm.label)
        for y, share, label in zip(ys, shares, labels):
            ax.text(share + 1, y, f"{share:.0f}%  ({label})", va="center", fontsize=8.5, color=INK)
    ax.set_yticks(range(len(measures)), measures, fontsize=9, color=INK)
    ax.invert_yaxis()
    ax.set_xlim(0, 140)
    ax.set_xticks(range(0, 101, 20))
    ax.set_xlabel("Percent", fontsize=9, color=MUTED, x=100 / 280)
    style(ax)
    ax.spines["bottom"].set_bounds(0, 100)
    fig.suptitle("How many proposed pairs block the claim?", x=0.01, ha="left", fontsize=11,
                 color=INK)
    fig.legend(loc="upper left", bbox_to_anchor=(0.005, 0.93), ncol=1, frameon=False, fontsize=9)
    fig.text(0.01, 0.01, "A pair blocks the claim when every claim element has a quote from one of "
             "its two patents that checks out against the patent text (stage 2).\nSource: "
             f"{', '.join(str(a.path) for a in arms)}.", fontsize=7.5, color=MUTED, va="bottom")
    fig.subplots_adjust(left=0.23, right=0.97, bottom=0.16, top=0.885 - 0.034 * len(arms))
    fig.savefig(out / "chart.png", dpi=200, facecolor="white")
    plt.close(fig)


def forty_note(forty: list[str], pn: str, who: str) -> str:
    if pn in forty:
        return f"examiner's patent,\nrank {forty.index(pn) + 1} of the {len(forty)} {who} chose"
    return f"examiner's patent,\nnot among the {len(forty)} {who} chose"


def forty_figure(title: str, lines: list[str], app: dict, who: str, source: str,
                 corpus: list[str], out: Path, show_truth: bool) -> None:
    """A worked-case grid: the 40 one search step chose, and the patents in blocking pairs.
    With show_truth, the examiner's patents are marked as context, not as a score."""
    forty = the_forty(app, corpus)
    in_blocks = {pn for c in blocking(app) for pn in (c["ref_a"], c["ref_b"])}
    keys = [(SENT, f"the {len(forty)} {who} chose"), (NOT_SENT, "not chosen"),
            (PROPOSED, "in a pair that blocks the claim")]
    truth = app["truth"] if show_truth else []
    if show_truth:
        keys.append((TRUTH, "examiner's patent (context)"))
    case_figure(title, lines, {"corpus": corpus, "sent": set(forty), "proposed": in_blocks,
                               "truth": truth},
                {pn: forty_note(forty, pn, who) for pn in truth}, keys, source, out)


def picker_line(app: dict) -> str:
    """What the short request did with the 40."""
    n, k = len(checked(app)), len(blocking(app))
    return (f"The picker reads only those 40 and proposes {n} pair{'s' * (n != 1)}; {k} block"
            f"{'s' * (k == 1)} the claim, with a checked quote for every element.")


def search_lines(search: dict, picked: dict) -> list[str]:
    """Caption for image 1: the Savant search call, then the picker on its 40."""
    usage = search["usage"]
    return [
        application_line(picked),
        f"All 1,199 patents go to Savant in one request: {usage['input_tokens']:,} input tokens "
        f"as billed by the API, {search['seconds']:.0f} seconds. It returns the 40 it would rely on.",
        picker_line(picked),
    ]


def embedding_lines(arm: Arm, app: dict, corpus: list[str]) -> list[str]:
    """Caption for image 2: the embedding 40, the picker, then where the examiner's patents sit."""
    both, one = reach(list(arm.apps.values()), corpus)
    held = len(set(app["truth"]) & set(the_forty(app, corpus)))
    return [
        application_line(app),
        "An embedding search scores every patent on its title, abstract and first 1,500 "
        "characters of claims, and keeps the closest 40.",
        picker_line(app),
        f"Context, not a score: {held} of the examiner's {len(app['truth'])} patents "
        f"{'is' if held == 1 else 'are'} in this 40. Across all {len(arm.apps)} applications the "
        f"embedding 40 held at least one for {one} and both for {both}.",
    ]


def pipeline(args: argparse.Namespace, corpus: list[str]) -> None:
    """New arms: chart from --arm stage 2 files; image 1 from --search and --picked, image 2
    from --slice (a stage 2 file of the embedding arm)."""
    arms = [load_arm(label, Path(path)) for label, path in args.arm]
    block_chart(common(arms) if args.common else arms, args.out)
    search, picked = load_arm("P", args.search), load_arm("S", args.picked)
    sliced = load_arm("B", args.slice)
    forty_figure("1  What was fed to Savant in one request",
                 search_lines(search.apps[args.app_id], picked.apps[args.app_id]),
                 picked.apps[args.app_id], "Savant", f"{args.search} and {args.picked}", corpus,
                 args.out / "1-one-request.png", show_truth=False)
    forty_figure("2  The same claim, searched by embeddings instead",
                 embedding_lines(sliced, sliced.apps[args.app_id], corpus),
                 sliced.apps[args.app_id], "the embedding search", str(args.slice), corpus,
                 args.out / "2-split.png", show_truth=True)


def found(app: dict) -> set[str]:
    """Examiner references named in the top three combinations."""
    return {pn for c in top_three(app) for pn in (c["ref_a"], c["ref_b"])} & set(app["truth"])


def overlap(run: Run) -> str:
    """The cross-arm counts the README quotes: who found what, and whether B could have."""
    a_apps = {a["app_id"]: a for a in run.arms["A"]["apps"]}
    b_apps = {b["app_id"]: b for b in run.arms["B"]["apps"]}
    a_hits = [k for k, a in a_apps.items() if found(a)]
    b_hits = [k for k, b in b_apps.items() if found(b)]
    outside = [k for k in a_hits if not found(a_apps[k]) & set(b_apps[k]["retrieved"])]
    both = sorted(set(a_hits) & set(b_hits))
    return (f"{run.date}: A proposed an examiner reference for {len(a_hits)} of {len(a_apps)}; "
            f"for {len(outside)} of those the reference was not in B's slice ({', '.join(outside)}). "
            f"B proposed one for {len(b_hits)}. Both arms for {len(both)} ({', '.join(both)}).")


def main() -> None:
    """Parse arguments, write the three images, print the cross-arm counts."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--case", type=Path, default=RESULTS / "2026-12-16",
                        help="results folder for the worked-case figures")
    parser.add_argument("--app-id", default="13330607", help="the worked-case application")
    parser.add_argument("--out", type=Path, default=Path("demo"))
    parser.add_argument("--arm", nargs=2, action="append", metavar=("LABEL", "FILE"),
                        help="an eval file for the chart, labelled 'S: ...'; repeat per arm")
    parser.add_argument("--common", action="store_true",
                        help="chart only the applications present in every --arm file")
    parser.add_argument("--search", type=Path, help="P-eval.json: the Savant search call, image 1")
    parser.add_argument("--picked", type=Path,
                        help="stage 2 file of the picker on Savant's 40 (S), image 1")
    parser.add_argument("--slice", type=Path, help="B-eval.json: the embedding 40, image 2")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    corpus = corpus_numbers()
    if args.arm:
        if not (args.search and args.picked and args.slice):
            raise SystemExit("--arm needs --search, --picked and --slice for the two images")
        pipeline(args, corpus)
        print(f"Wrote chart.png, 1-one-request.png and 2-split.png to {args.out}/")
        return
    runs = find_runs()
    chart(runs, corpus, args.out)
    for run in runs:
        print(overlap(run))
    case = load_run(args.case)
    one_request(case, args.app_id, corpus, args.out)
    split(case, args.app_id, corpus, args.out)
    print(f"Wrote chart.png, 1-one-request.png and 2-split.png to {args.out}/")


if __name__ == "__main__":
    main()
