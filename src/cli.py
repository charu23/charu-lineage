import argparse
from pathlib import Path

from src.lineage import render_lineage_report


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generate a lineage report from a legacy SQL file."
    )
    parser.add_argument(
        "sql_path",
        type=Path,
        help="Path to the input SQL file to analyze.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("lineage"),
        help="Directory to write the generated lineage report.",
    )
    args = parser.parse_args()
    if not args.sql_path.exists():
        print(f"Error: SQL file not found: {args.sql_path}")
        return 1

    report = render_lineage_report(args.sql_path, args.output_dir)
    print(report.summary_line)
    print(report.open_html_command)
    print(report.open_readme_command)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
