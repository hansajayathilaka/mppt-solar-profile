#!/usr/bin/env python3
"""
Test script to verify TUI components without interactive input
"""

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich import box

console = Console()

# Test 1: Banner
console.print("\n[bold cyan]Test 1: Banner Display[/bold cyan]")
banner = """
╔═══════════════════════════════════════════════════════════════════╗
║                                                                   ║
║           SOLAR MONITOR - Generation Profile Analysis             ║
║                                                                   ║
║     Estimate and Compare Solar Generation Profiles with AI        ║
║                                                                   ║
╚═══════════════════════════════════════════════════════════════════╝
"""
console.print(banner, style="bold cyan")

# Test 2: Panel
console.print("\n[bold cyan]Test 2: Panel Display[/bold cyan]")
console.print(Panel(
    "[bold]This is a test panel[/bold]\n\nWith multiple lines of content.",
    title="Test Panel",
    border_style="green"
))

# Test 3: Table
console.print("\n[bold cyan]Test 3: Table Display[/bold cyan]")
table = Table(title="Available Accounts (Sample)", box=box.ROUNDED, show_header=True, header_style="bold magenta")
table.add_column("Account #1", style="cyan", justify="center")
table.add_column("Account #2", style="cyan", justify="center")
table.add_column("Account #3", style="cyan", justify="center")
table.add_column("Account #4", style="cyan", justify="center")

table.add_row("300096808", "300460611", "300504809", "300620210")
table.add_row("300721102", "300793306", "302126605", "302194211")

console.print(table)

# Test 4: Results Table
console.print("\n[bold cyan]Test 4: Results Table[/bold cyan]")
results_table = Table(title="Analysis Results (Sample)", box=box.ROUNDED, show_header=True, header_style="bold magenta")
results_table.add_column("Metric", style="cyan", justify="left")
results_table.add_column("Value", style="yellow", justify="right")

results_table.add_row("Estimated Total Energy", "45.1234 kWh")
results_table.add_row("Actual Total Energy", "43.5678 kWh")
results_table.add_row("Total Error", "1.56 kWh (3.45%)")
results_table.add_row("─" * 30, "─" * 20)
results_table.add_row("MAE (Mean Absolute Error)", "0.2345 kW")
results_table.add_row("RMSE (Root Mean Square Error)", "0.3456 kW")
results_table.add_row("MAPE (Mean Absolute % Error)", "4.56%")

console.print(results_table)

# Test 5: Configuration Table
console.print("\n[bold cyan]Test 5: Configuration Summary[/bold cyan]")
summary_table = Table(box=box.DOUBLE_EDGE, show_header=False, padding=(0, 2))
summary_table.add_column("Parameter", style="bold cyan")
summary_table.add_column("Value", style="yellow")

summary_table.add_row("Reference Account", "303034105")
summary_table.add_row("Nearby Accounts", "302223405, 303791906, 300504809, 302597702")
summary_table.add_row("Analysis Date", "2025-08-22")
summary_table.add_row("Power Parameter", "1")
summary_table.add_row("Min Distance", "None")
summary_table.add_row("Output Directory", "output")

console.print(Panel(summary_table, title="Analysis Configuration", border_style="bold green"))

# Test 6: Success Message
console.print("\n[bold cyan]Test 6: Success Panel[/bold cyan]")
console.print(Panel(
    "[bold green]✓ Analysis Complete![/bold green]\n\n"
    "All results saved to: [cyan]output/[/cyan]\n\n"
    "Files generated:\n"
    "  • weighted_cloud_cover_303034105_8-22-2025.png\n"
    "  • estimated_generation_303034105_8-22-2025.png\n"
    "  • comparison_303034105_8-22-2025.png",
    title="Success",
    border_style="green"
))

console.print("\n[bold green]✓ All TUI components working correctly![/bold green]\n")
