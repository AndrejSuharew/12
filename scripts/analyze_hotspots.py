import csv
import subprocess
from pathlib import Path

import matplotlib.pyplot as plt
from radon.complexity import cc_visit
from radon.raw import analyze

OUTPUT_DIR = Path("docs/03-quality")
DATA_DIR = OUTPUT_DIR / "data"
CSV_PATH = DATA_DIR / "hotspots.csv"
PLOT_PATH = OUTPUT_DIR / "hotspots_scatter.png"


def get_git_change_frequency(target_prefix: str = "app/") -> dict[str, int]:
    """Считает количество коммитов для каждого файла по истории Git."""
    cmd = ["git", "log", "--format=format:", "--name-only"]
    result = subprocess.run(cmd, capture_output=True, text=True, check=True)
    freq: dict[str, int] = {}
    for line in result.stdout.splitlines():
        filepath = line.strip()
        if filepath.startswith(target_prefix) and filepath.endswith(".py"):
            freq[filepath] = freq.get(filepath, 0) + 1
    return freq


def analyze_files(freq_map: dict[str, int]) -> list[dict[str, object]]:
    """Собирает метрики сложности (CC) и строк кода (LOC) для файлов в app/."""
    rows: list[dict[str, object]] = []
    for py_file in sorted(Path("app").glob("*.py")):
        if py_file.name == "__init__.py":
            continue
        rel_path = py_file.as_posix()
        source = py_file.read_text(encoding="utf-8")

        blocks = cc_visit(source)
        total_cc = sum(b.complexity for b in blocks) if blocks else 1
        max_cc = max((b.complexity for b in blocks), default=1)
        raw_metrics = analyze(source)
        commits = freq_map.get(rel_path, 1)

        rows.append(
            {
                "file": rel_path,
                "commits": commits,
                "total_cc": total_cc,
                "max_cc": max_cc,
                "loc": raw_metrics.loc,
                "hotspot_score": commits * total_cc,
            }
        )
    return sorted(rows, key=lambda r: int(r["hotspot_score"]), reverse=True)


def save_csv(rows: list[dict[str, object]]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    fieldnames = ["file", "commits", "total_cc", "max_cc", "loc", "hotspot_score"]
    with CSV_PATH.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def plot_scatter(rows: list[dict[str, object]]) -> None:
    plt.figure(figsize=(9, 6))
    x_vals = [int(r["commits"]) for r in rows]
    y_vals = [int(r["total_cc"]) for r in rows]
    sizes = [max(int(r["loc"]) * 3, 60) for r in rows]

    plt.scatter(
        x_vals, y_vals, s=sizes, alpha=0.75, color="#2563eb", edgecolors="black"
    )

    for row in rows:
        plt.annotate(
            str(row["file"]),
            (int(row["commits"]), int(row["total_cc"])),
            textcoords="offset points",
            xytext=(6, 6),
            fontsize=9,
        )

    # Медианные линии для выделения правого верхнего квадранта (горячих точек)
    if x_vals and y_vals:
        plt.axvline(
            sum(x_vals) / len(x_vals), color="gray", linestyle="--", linewidth=1
        )
        plt.axhline(
            sum(y_vals) / len(y_vals), color="gray", linestyle="--", linewidth=1
        )

    plt.title("Диаграмма рассеяния горячих точек кода (OptiPlan)")
    plt.xlabel("Частота изменений (количество коммитов в Git)")
    plt.ylabel("Суммарная цикломатическая сложность (Radon CC)")
    plt.grid(True, linestyle=":", alpha=0.6)
    plt.tight_layout()
    plt.savefig(PLOT_PATH, dpi=150)
    plt.close()


if __name__ == "__main__":
    frequencies = get_git_change_frequency("app/")
    metrics = analyze_files(frequencies)
    save_csv(metrics)
    plot_scatter(metrics)
    print(f"Сохранено: {CSV_PATH} и {PLOT_PATH}")
