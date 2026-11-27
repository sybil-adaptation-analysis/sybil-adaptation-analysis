from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

INPUT_DIR = Path('.')
OUTPUT_DIR = Path('.')
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

TARGET_HOURS = 3
WINDOWS_MINUTES = [30, 5, 1]
POPULATIONS = ['rejected', 'control']


def analyse_restarts(csv_path):
    df = pd.read_csv(csv_path)

    # Keep only the first detected restart per relay and population.
    first = (
        df.sort_values('restart_time')
        .drop_duplicates(['population', 'fingerprint'], keep='first')
        .copy()
    )

    first['lifetime_seconds'] = (
        first['restart_time'] - first['estimated_actual_start']
    )

    stats = {}
    for population in POPULATIONS:
        lifetime = first.loc[
            first['population'] == population, 'lifetime_seconds'
        ]
        total = len(lifetime)
        stats[population] = {
            'total': total,
            'median_hours': lifetime.median() / 3600,
            'windows': {},
        }

        for minutes in WINDOWS_MINUTES:
            count = int((
                (lifetime - TARGET_HOURS * 3600).abs() <= minutes * 60
            ).sum())
            percentage = 100 * count / total if total else float('nan')
            stats[population]['windows'][minutes] = (count, percentage)

    return stats


def format_table(title, stats):
    rows = [('Total fingerprints with detected restarts', *[
        f"{stats[p]['total']:,}" for p in POPULATIONS
    ])]

    for minutes in WINDOWS_MINUTES:
        unit = 'minute' if minutes == 1 else 'minutes'
        rows.append((f'Within +/- {minutes} {unit} of 3h', *[
            f'{count:,} ({percentage:.2f}%)'
            for count, percentage in (
                stats[p]['windows'][minutes] for p in POPULATIONS
            )
        ]))

    rows.append(('Median lifetime before first restart', *[
        f"{stats[p]['median_hours']:.2f} h" for p in POPULATIONS
    ]))

    header = f"{'First restart':<48}{'Rejected':>20}{'Controls':>20}"
    separator = '-' * len(header)
    lines = [title, separator, header, separator]
    lines.extend(f'{label:<48}{r:>20}{c:>20}' for label, r, c in rows)
    lines.append(separator)
    return '\n'.join(lines)


def plot_restarts(stats):
    plt.rcParams.update({
        'font.family': 'serif',
        'font.size': 11,
        'pdf.fonttype': 42,
    })

    labels = [r'3h $\pm$ 30 minutes', r'3h $\pm$ 5 minutes',
              r'3h $\pm$ 1 minute']
    rejected = [stats['rejected']['windows'][m][1] for m in WINDOWS_MINUTES]
    controls = [stats['control']['windows'][m][1] for m in WINDOWS_MINUTES]

    fig, ax = plt.subplots(figsize=(7, 3))
    y = np.arange(len(labels))
    height = 0.30

    bars_rejected = ax.barh(y - height / 2, rejected, height,
                           label='Rejected', color='#D97757')
    bars_controls = ax.barh(y + height / 2, controls, height,
                           label='Controls', color='#6489BE')

    for bars in (bars_rejected, bars_controls):
        ax.bar_label(bars, fmt='%.2f%%', padding=4, fontsize=10)

    ax.set_yticks(y, labels)
    ax.invert_yaxis()
    ax.set_title('First detected restart around 3 hours')
    ax.set_xlabel('Percentage of relays with detected restarts (%)')
    ax.set_xlim(0, max(1, max(rejected + controls) * 1.22))
    ax.set_axisbelow(True)
    ax.grid(axis='x', linestyle='--', alpha=0.3)
    for spine in ('top', 'right', 'left'):
        ax.spines[spine].set_visible(False)
    ax.tick_params(axis='y', length=0)
    ax.legend(loc='lower right', frameon=False)

    fig.tight_layout()
    fig.savefig(OUTPUT_DIR / 'first_restart_around_3h.pdf', bbox_inches='tight')
    plt.close(fig)


def main():
    all_stats = analyse_restarts(INPUT_DIR / 'all_restart_events.csv')
    three_hour_stats = analyse_restarts(INPUT_DIR / '3h_restart_events.csv')

    report = '\n\n'.join([
        format_table('1. Entire investigated population', all_stats),
        format_table('2. Relays exhibiting three-hour publication intervals',
                     three_hour_stats),
        'Percentages are relative to fingerprints with detected restarts.',
        'Each fingerprint contributes its first detected restart per population.',
    ])

    output_path = OUTPUT_DIR / 'first_restart_statistics.txt'
    output_path.write_text(report + '\n', encoding='utf-8')
    print(report)
    plot_restarts(three_hour_stats)


if __name__ == '__main__':
    main()
