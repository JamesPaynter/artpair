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


def forty_note(forty: list[str], pn: str, who: str) -> str:
    """Where one examiner patent sits in a 40-patent list (context, not a score)."""
    if pn in forty:
        return f"examiner's patent,\nrank {forty.index(pn) + 1} of the {len(forty)} {who} chose"
    return f"examiner's patent,\nnot among the {len(forty)} {who} chose"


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
    keys = [(SENT, "sent"), (PROPOSED, "in a proposed pair")]
    case_figure("1  What was fed to Savant in one request", lines,
                {"corpus": corpus, "sent": sent_to_model(app, corpus), "proposed": proposed,
                 "truth": []}, {}, keys, f"{run.folder}/A-eval.json", out / "1-one-request.png")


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
        f"Context, not a score: {held} of the examiner's {len(app['truth'])} patents "
        f"{'is' if held == 1 else 'are'} in this {len(sent)}. Across the {len(arm)} eval "
        f"applications the slice held at least one for {any_sent} and both for {both_sent}.",
    ]
    notes = {pn: forty_note(app["retrieved"], pn, "the retriever") for pn in app["truth"]}
    keys = [(SENT, "sent"), (NOT_SENT, "not sent"), (PROPOSED, "in a proposed pair"),
            (TRUTH, "examiner's patent (context)")]
    case_figure("2  The same input, split down to a retrieved slice", lines,
                {"corpus": corpus, "sent": sent, "proposed": proposed, "truth": app["truth"]},
                notes, keys, f"{run.folder}/B-eval.json", out / "2-split.png")


SLOT = {"PP": "#257de0", "B": "#f47230", "O": "#8c8c8c", "S": "#6a4ce2", "A": "#00b894",
        "P": "#f2a600", "C": "#ee7fac", "D": "#008a17"}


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


def checked(app: dict, top: int | None = None) -> list[dict]:
    """Pairs that went through stage 2 (obf.requote), first `top` by rank when given."""
    pairs = sorted((c for c in app.get("combinations", []) if "verified_v2" in c),
                   key=lambda c: c["rank"])
    return pairs[:top] if top else pairs


def blocking(app: dict, top: int | None = None) -> list[dict]:
    """Pairs that block the claim: every element has a stage 2 quote that checks out."""
    return [c for c in checked(app, top) if c["verified_v2"]]


def patents(pairs: list[dict]) -> set[str]:
    return {pn for c in pairs for pn in (c["ref_a"], c["ref_b"])}


def block_counts(arm: Arm, top: int) -> tuple[int, int, int, int]:
    """Blocking pairs, pairs checked, applications with a blocking pair, applications."""
    apps = list(arm.apps.values())
    return (sum(len(blocking(a, top)) for a in apps), sum(len(checked(a, top)) for a in apps),
            sum(bool(blocking(a, top)) for a in apps), len(apps))


def block_chart(arms: list[Arm], top: int, out: Path) -> None:
    """demo/chart.png: per arm, the share of its first `top` pairs that block the claim, and the
    share of applications with at least one blocking pair among them."""
    measures = ["Pairs that block the claim", "Applications with at least\none pair that blocks it"]
    fig, ax = plt.subplots(figsize=(9, 1.6 + 0.9 * len(measures) * len(arms) ** 0.5))
    height = 0.8 / len(arms)
    for slot, arm in enumerate(arms):
        blocks, pairs, apps_with, n = block_counts(arm, top)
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
    fig.suptitle(f"How many proposed pairs block the claim? First {top} pairs per application",
                 x=0.01, ha="left", fontsize=11, color=INK)
    fig.legend(loc="upper left", bbox_to_anchor=(0.005, 0.93), ncol=1, frameon=False, fontsize=9)
    same = len({frozenset(a.apps) for a in arms}) == 1
    scope = "The same applications in every arm. " if same else "Arms cover different applications. "
    fig.text(0.01, 0.01, f"{scope}A pair blocks the claim when every claim element has a quote "
             "from one of its two patents\nthat checks out against the patent text (stage 2). "
             f"Source: {', '.join(str(a.path) for a in arms)}.", fontsize=7.5, color=MUTED,
             va="bottom", wrap=True)
    fig.subplots_adjust(left=0.23, right=0.97, bottom=0.18, top=0.885 - 0.034 * len(arms))
    fig.savefig(out / "chart.png", dpi=200, facecolor="white")
    plt.close(fig)


def grid_figure(title: str, lines: list[str], corpus: list[str], marks: dict,
                keys: list[tuple[str, str]], source: str, out: Path) -> None:
    """A worked-case grid. marks: sent, blocks (dark blue) and other (black) patent sets."""
    case_figure(title, lines, {"corpus": corpus, "sent": marks["sent"],
                               "proposed": marks["blocks"], "truth": sorted(marks["other"])},
                {}, keys, source, out)


def search_lines(search: dict, picked: dict, top: int) -> list[str]:
    """Caption for image 1: the whole-corpus request, then the check on its pairs."""
    usage, n_all = search["usage"], len(checked(picked))
    returned = (f"It returns {len(search['pairs'])} pairs and nothing else." if "ranked" not in
                search else f"It returns up to 40 patents, ranked.")
    return [
        application_line(search),
        f"All 1,199 patents go to Savant in one request: {usage['input_tokens']:,} input tokens "
        f"as billed by the API, {search['seconds']:.0f} seconds. {returned}",
        f"A short check reads each pair's two patents in full. Of the first {n_all} pairs, "
        f"{len(blocking(picked))} block the claim, with a checked quote for every element; "
        f"of the first {top}, {len(blocking(picked, top))}.",
    ]


def embedding_lines(app: dict, savant: dict) -> list[str]:
    """Caption for image 2: the embedding 40, its picker, and Savant's blocking patents."""
    forty, found = set(app["retrieved"]), patents(blocking(savant))
    n, k = len(checked(app)), len(blocking(app))
    return [
        application_line(app),
        "An embedding search scores every patent on its title, abstract and first 1,500 "
        "characters of claims, and keeps the closest 40.",
        f"The picker reads only those 40 and proposes {n} pair{'s' * (n != 1)}; {k} block"
        f"{'s' * (k == 1)} the claim.",
        f"Savant's blocking pairs for this claim use {len(found)} patents. "
        f"{len(found & forty)} of them {'is' if len(found & forty) == 1 else 'are'} in this 40.",
    ]


def pipeline(args: argparse.Namespace, corpus: list[str]) -> None:
    """Chart from --arm stage 2 files; image 1 from --search (the whole-corpus request) and
    --picked (its stage 2 file); image 2 from --slice (the embedding arm's stage 2 file)."""
    arms = [load_arm(label, Path(path)) for label, path in args.arm]
    block_chart(common(arms) if args.common else arms, args.top, args.out)
    search = load_arm("search", args.search).apps[args.app_id]
    savant = load_arm("picked", args.picked).apps[args.app_id]
    sliced = load_arm("B", args.slice).apps[args.app_id]
    grid_figure("1  What was fed to Savant in one request", search_lines(search, savant, args.top),
                corpus, {"sent": set(corpus), "blocks": patents(blocking(savant)), "other": set()},
                [(SENT, "sent"), (PROPOSED, "in a pair that blocks the claim")],
                f"{args.search} and {args.picked}", args.out / "1-one-request.png")
    outside = patents(blocking(savant)) - set(sliced["retrieved"])
    grid_figure("2  The same claim, searched by embeddings instead",
                embedding_lines(sliced, savant), corpus,
                {"sent": set(sliced["retrieved"]), "blocks": patents(blocking(sliced)),
                 "other": outside},
                [(SENT, "the 40 the embedding search chose"), (NOT_SENT, "not chosen"),
                 (PROPOSED, "in a pair that blocks, from these 40"),
                 (TRUTH, "in a pair that blocks, found by Savant reading all 1,199")],
                str(args.slice), args.out / "2-split.png")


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
    parser.add_argument("--search", type=Path,
                        help="the whole-corpus request's eval file (tokens, seconds), image 1")
    parser.add_argument("--picked", type=Path, help="its stage 2 file (blocking pairs), image 1")
    parser.add_argument("--top", type=int, default=3,
                        help="pairs per application compared in the chart (like for like)")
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
