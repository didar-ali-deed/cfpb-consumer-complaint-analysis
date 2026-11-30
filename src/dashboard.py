"""Create a static CFPB complaint dashboard from ETL summary exports."""
import argparse
import textwrap
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

from .config import PROCESSED, REPORTS


def build_dashboard(input_dir=PROCESSED, output=REPORTS / 'cfpb_dashboard.png'):
    """Render and save a summary dashboard using the generated view CSVs."""
    input_dir = Path(input_dir)
    output = Path(output)
    required = {
        'overview': input_dir / 'vw_complaint_overview.csv',
        'monthly': input_dir / 'vw_monthly_complaints.csv',
        'product': input_dir / 'vw_product_analysis.csv',
        'issue': input_dir / 'vw_issue_analysis.csv',
    }
    missing = [str(path) for path in required.values() if not path.is_file()]
    if missing:
        raise FileNotFoundError(
            'Dashboard summary exports not found. Run `python run_pipeline.py` first. '
            f'Missing: {", ".join(missing)}'
        )

    overview, monthly, product, issue = [
        pd.read_csv(path) for path in required.values()
    ]
    if overview.empty:
        raise ValueError('The complaint overview export is empty.')

    total = int(overview.loc[0, 'total_complaints'])
    timely_pct = float(overview.loc[0, 'timely_response_pct'])
    late = int(overview.loc[0, 'late_responses'])
    product = product.nlargest(6, 'total_complaints').sort_values('total_complaints')
    issue = issue.nlargest(6, 'total_complaints').sort_values('total_complaints')
    monthly['month'] = pd.to_datetime(monthly['year_month'], format='%Y-%m', errors='coerce')
    monthly = monthly.dropna(subset=['month']).sort_values('month')

    sns.set_theme(style='whitegrid', context='notebook', font_scale=0.9)
    fig = plt.figure(figsize=(15, 10), facecolor='#f4f7fb')
    grid = fig.add_gridspec(
        3, 2, height_ratios=[0.72, 1.5, 2.0], hspace=0.48, wspace=0.48,
        left=0.08, right=0.97, top=0.88, bottom=0.11,
    )
    fig.suptitle(
        'CFPB CONSUMER COMPLAINTS', x=0.08, y=0.965, ha='left',
        fontsize=22, fontweight='bold', color='#14213d',
    )
    fig.text(
        0.08, 0.925, 'Volume, product mix, and source-reported response timeliness',
        ha='left', fontsize=11, color='#52627a',
    )

    kpi_grid = grid[0, :].subgridspec(1, 3, wspace=0.12)
    cards = [
        ('COMPLAINTS', f'{total:,}', '#2563eb'),
        ('SOURCE-REPORTED TIMELY', f'{timely_pct:.2f}%', '#0f766e'),
        ('SOURCE-LABELED LATE', f'{late:,}', '#d97706'),
    ]
    for idx, (label, value, color) in enumerate(cards):
        ax = fig.add_subplot(kpi_grid[0, idx])
        ax.set_facecolor('white')
        for spine in ax.spines.values():
            spine.set_color('#dce4ef')
        ax.set_xticks([])
        ax.set_yticks([])
        ax.text(0.06, 0.68, label, transform=ax.transAxes, fontsize=9,
                color='#64748b', fontweight='bold')
        ax.text(0.06, 0.18, value, transform=ax.transAxes, fontsize=25,
                color=color, fontweight='bold')

    ax = fig.add_subplot(grid[1, :])
    if not monthly.empty:
        sns.lineplot(data=monthly, x='month', y='total_complaints', ax=ax,
                     color='#2563eb', linewidth=2.2)
        ax.fill_between(monthly['month'], monthly['total_complaints'],
                        color='#60a5fa', alpha=0.18)
    ax.set_yscale('log')
    ax.set_title('Monthly complaint volume (log scale)', loc='left', fontweight='bold', color='#14213d')
    ax.set_xlabel('Received month')
    ax.set_ylabel('Complaints')
    ax.tick_params(axis='x', rotation=0)

    for position, frame, label_col, name, color in [
        (grid[2, 0], product, 'product', 'Top products by complaint volume', '#0f766e'),
        (grid[2, 1], issue, 'issue', 'Top issues by complaint volume', '#7c3aed'),
    ]:
        ax = fig.add_subplot(position)
        frame = frame.copy()
        frame['display_label'] = frame[label_col].fillna('Unknown').astype(str).map(
            lambda label: textwrap.fill(label, width=24)
        )
        sns.barplot(data=frame, x='total_complaints', y='display_label',
                    color=color, ax=ax)
        ax.set_title(name, loc='left', fontweight='bold', color='#14213d')
        ax.set_xlabel('Complaints')
        ax.set_ylabel('')
        ax.tick_params(axis='y', labelsize=7.5, pad=5)
        ax.grid(axis='y', visible=False)

    fig.text(
        0.08, 0.045,
        'Source: first 100,000 source-ordered CFPB rows in this project; this subset is not '
        'statistically representative. Timeliness is the source label, not an independent '
        'service-quality measure. See reports/data_quality_report.md.',
        ha='left', fontsize=8.5, color='#52627a', wrap=True,
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=180, facecolor=fig.get_facecolor(), bbox_inches='tight')
    plt.close(fig)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input-dir', default=str(PROCESSED), help='ETL summary export directory')
    parser.add_argument('--output', default=str(REPORTS / 'cfpb_dashboard.png'))
    args = parser.parse_args()
    print(f'Saved dashboard to {build_dashboard(args.input_dir, args.output)}')


if __name__ == '__main__':
    main()
