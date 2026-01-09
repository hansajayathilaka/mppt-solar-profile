#!/usr/bin/env python3
"""
Interactive TUI for Solar Monitor Analysis using Rich framework
Guides users through the generation profile comparison process
"""

import os
import sys
from pathlib import Path

# Rich imports for beautiful terminal UI
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn
from rich.prompt import Prompt, Confirm
from rich.layout import Layout
from rich.live import Live
from rich.text import Text
from rich import box
from rich.markdown import Markdown

# Questionary for interactive prompts
import questionary
from questionary import Style

# Application imports
from generation_profile_comparison import GenerationProfileComparator
from weighted_cloud_cover import WeightedCloudCoverCalculator
from solar_monitor import SolarMonitor


def searchable_checkbox(question, choices, custom_style):
    """
    Provides a searchable interface for selecting multiple items.
    Uses autocomplete with a filtering mechanism to make selection easier with many items.
    """
    selected = []
    console = Console()

    while True:
        # Display current selections
        if selected:
            console.print(f"\n[bold cyan]Currently selected: {len(selected)} account(s)[/bold cyan]")
            for item in selected:
                console.print(f"  ✓ {item}")

        # Get remaining choices (exclude already selected)
        remaining = [choice for choice in choices if choice not in selected]

        if not remaining:
            console.print("\n[bold green]All available accounts selected![/bold green]")
            break

        # Display instruction
        console.print(f"\n[italic]Type to search ({len(remaining)} accounts remaining), or press Enter without input to finish[/italic]")

        try:
            # Use autocomplete for searching/filtering
            account = questionary.autocomplete(
                "Add account (Enter to finish):",
                choices=remaining,
                default="",
                style=custom_style
            ).ask()

            if account:
                selected.append(account)
                console.print(f"[bold green]✓ Added: {account}[/bold green]")
            else:
                # User pressed Enter without input - finish selection
                if selected:
                    console.print(f"\n[bold cyan]Selection complete: {len(selected)} account(s) selected[/bold cyan]")
                else:
                    console.print("\n[bold red]No accounts selected.[/bold red]")
                break
        except (KeyboardInterrupt, EOFError):
            # Allow user to exit by pressing Ctrl+C or other interrupts
            if selected:
                console.print(f"\n[bold cyan]Selection complete: {len(selected)} account(s) selected[/bold cyan]")
            else:
                console.print("\n[bold red]No accounts selected.[/bold red]")
            break

    return selected if selected else None


# Custom style for questionary
custom_style = Style([
    ('qmark', 'fg:#673ab7 bold'),
    ('question', 'bold'),
    ('answer', 'fg:#f44336 bold'),
    ('pointer', 'fg:#673ab7 bold'),
    ('highlighted', 'fg:#673ab7 bold'),
    ('selected', 'fg:#cc5454'),
    ('separator', 'fg:#cc5454'),
    ('instruction', ''),
    ('text', ''),
    ('disabled', 'fg:#858585 italic')
])


class SolarMonitorTUI:
    """Rich-based Text User Interface for Solar Monitor"""

    quick_run_config = {
        'reference_sheet': "701309510",
        'nearby_sheets': ["704468105", "702349307", "707936207", "700192405"],
        'specific_date': "2025-11-27",
        'power': 1,
        'min_distance': None,
        'output_dir': "results-2025-11-27"
    }

    def __init__(self, excel_file="data\Book4.xlsx", accounts_csv="data\HOUSE DEVICE MAPPING.csv"):
        self.console = Console()
        self.comparator = GenerationProfileComparator(excel_file=excel_file, accounts_csv=accounts_csv)
        self.monitor = SolarMonitor(excel_file=excel_file, accounts_csv=accounts_csv)
        self.weighted_calculator = WeightedCloudCoverCalculator(excel_file=excel_file, accounts_csv=accounts_csv)

    def show_banner(self):
        """Display application banner"""
        banner = """
  ╔═══════════════════════════════════════════════════════════════════╗
  ║                                                                   ║
  ║           SOLAR MONITOR - Generation Profile Analysis             ║
  ║                                                                   ║
  ║     Estimate and Compare Solar Generation Profiles with AI        ║
  ║                                                                   ║
  ╚═══════════════════════════════════════════════════════════════════╝
        """
        self.console.print(banner, style="bold cyan")

    def show_panel(self, content, title, style="cyan"):
        """Display content in a panel"""
        self.console.print(Panel(content, title=title, border_style=style, padding=(1, 2)))

    def display_available_accounts(self):
        """Display all available accounts in a rich table"""
        sheet_names = self.monitor.get_sheet_names()

        table = Table(title="Available Accounts", box=box.ROUNDED, show_header=True, header_style="bold magenta")

        # Create 4 columns
        for i in range(4):
            table.add_column(f"Account #{i+1}", style="cyan", justify="center")

        # Add rows
        rows = []
        for i in range(0, len(sheet_names), 4):
            row = sheet_names[i:i+4]
            # Pad row if necessary
            while len(row) < 4:
                row.append("")
            rows.append(row)

        for row in rows:
            table.add_row(*row)

        self.console.print(table)
        self.console.print(f"\n[bold green]Total accounts: {len(sheet_names)}[/bold green]\n")

        return sheet_names

    def display_account_info(self, account, location):
        """Display account information in a formatted way"""
        if location:
            info = f"""
[bold]Account:[/bold] {location['account_no']}
[bold]Latitude:[/bold] {location['latitude']:.6f}
[bold]Longitude:[/bold] {location['longitude']:.6f}
            """
            self.console.print(Panel(info, title=f"Account {account}", border_style="green"))
            return True
        else:
            self.console.print(f"[bold red]✗ No location data found for account '{account}'[/bold red]")
            return False

    def display_nearby_accounts(self, accounts):
        """Display nearby accounts with their locations"""
        table = Table(title="Nearby Accounts", box=box.SIMPLE, show_header=True, header_style="bold yellow")
        table.add_column("Account", style="cyan")
        table.add_column("Latitude", style="green", justify="right")
        table.add_column("Longitude", style="green", justify="right")
        table.add_column("Status", style="magenta")

        for acc in accounts:
            loc = self.monitor.get_location(acc)
            if loc:
                table.add_row(
                    acc,
                    f"{loc['latitude']:.6f}",
                    f"{loc['longitude']:.6f}",
                    "✓ Found"
                )
            else:
                table.add_row(acc, "-", "-", "✗ Not found")

        self.console.print(table)

    def display_summary(self, config):
        """Display configuration summary"""
        summary_table = Table(box=box.DOUBLE_EDGE, show_header=False, padding=(0, 2))
        summary_table.add_column("Parameter", style="bold cyan")
        summary_table.add_column("Value", style="yellow")

        summary_table.add_row("Reference Account", config['reference_sheet'])
        summary_table.add_row("Nearby Accounts", ", ".join(config['nearby_sheets']))
        summary_table.add_row("Analysis Date", config['specific_date'])
        summary_table.add_row("Power Parameter", str(config['power']))
        summary_table.add_row("Min Distance", str(config['min_distance']) if config['min_distance'] else "None")
        summary_table.add_row("Output Directory", config['output_dir'])

        self.console.print(Panel(summary_table, title="Analysis Configuration", border_style="bold green"))

    def display_results(self, comparison):
        """Display analysis results in a formatted table"""
        results_table = Table(title="Analysis Results", box=box.ROUNDED, show_header=True, header_style="bold magenta")
        results_table.add_column("Metric", style="cyan", justify="left")
        results_table.add_column("Value", style="yellow", justify="right")

        results_table.add_row("Estimated Total Energy", f"{comparison['estimated_total']:.4f} kWh")
        results_table.add_row("Actual Total Energy", f"{comparison['actual_total']:.4f} kWh")
        results_table.add_row("Total Error", f"{comparison['total_error']:.2f} kWh ({comparison['relative_error']:.2f}%)")
        results_table.add_row("─" * 30, "─" * 20)
        results_table.add_row("MAE (Mean Absolute Error)", f"{comparison['mae']:.4f} kW")
        results_table.add_row("RMSE (Root Mean Square Error)", f"{comparison['rmse']:.4f} kW")
        results_table.add_row("MAPE (Mean Absolute % Error)", f"{comparison['mape']:.2f}%")

        self.console.print(results_table)

    def show_image_info(self, image_path, title, description):
        """Display image information and attempt to open it"""
        if os.path.exists(image_path):
            self.console.print(Panel(
                f"[bold green]✓ Image saved:[/bold green] {image_path}\n\n"
                f"[italic]{description}[/italic]",
                title=title,
                border_style="green"
            ))

            # Try to open image
            try:
                if sys.platform == "darwin":  # macOS
                    os.system(f"open '{image_path}' 2>/dev/null")
                elif sys.platform == "linux":
                    os.system(f"xdg-open '{image_path}' 2>/dev/null &")
                elif sys.platform == "win32":
                    os.system(f"start '{image_path}'")
            except:
                pass

            Prompt.ask("\n[bold cyan]Press Enter to continue[/bold cyan]")
        else:
            self.console.print(f"[bold red]✗ Image not found: {image_path}[/bold red]")

    def run_analysis_mode(self):
        """Run the full generation profile comparison analysis"""
        self.console.clear()
        self.show_banner()

        self.show_panel(
            "[bold]This tool will help you compare estimated vs actual generation profiles.[/bold]\n\n"
            "You'll provide a reference account and nearby accounts for estimation.",
            "Welcome to Solar Monitor",
            "cyan"
        )

        # Step 1: Display available accounts
        self.console.print("\n[bold cyan]═══ Step 1: Available Accounts ═══[/bold cyan]\n")
        sheet_names = self.display_available_accounts()

        # Step 2: Get reference account
        self.console.print("\n[bold cyan]═══ Step 2: Select Reference Account ═══[/bold cyan]\n")

        reference_sheet = questionary.autocomplete(
            "Enter the reference account number:",
            choices=sheet_names,
            default="",
            style=custom_style
        ).ask()

        if not reference_sheet:
            self.console.print("[bold red]Operation cancelled.[/bold red]")
            return

        # Verify reference account location
        location = self.monitor.get_location(reference_sheet)
        if not self.display_account_info(reference_sheet, location):
            return

        # Step 3: Get nearby accounts
        self.console.print("\n[bold cyan]═══ Step 3: Select Nearby Accounts ═══[/bold cyan]\n")
        self.console.print("[italic]Select accounts geographically close to the reference account.[/italic]\n")

        nearby_sheets = searchable_checkbox(
            "Select nearby accounts:",
            choices=[acc for acc in sheet_names if acc != reference_sheet],
            custom_style=custom_style
        )

        if not nearby_sheets:
            self.console.print("[bold red]No accounts selected. Operation cancelled.[/bold red]")
            return

        self.display_nearby_accounts(nearby_sheets)

        # Step 4: Get date
        self.console.print("\n[bold cyan]═══ Step 4: Analysis Date ═══[/bold cyan]\n")
        specific_date = questionary.text(
            "Enter the date to analyze (YYYY-MM-DD):",
            default="2025-08-22",
            style=custom_style
        ).ask()

        # Step 5: Get parameters
        self.console.print("\n[bold cyan]═══ Step 5: Calculation Parameters ═══[/bold cyan]\n")

        power_str = questionary.text(
            "Power parameter for distance weighting:",
            default="1",
            style=custom_style
        ).ask()

        try:
            power = int(power_str)
        except:
            self.console.print("[yellow]Invalid power value, using default: 1[/yellow]")
            power = 1

        use_min_distance = questionary.confirm(
            "Use minimum distance threshold?",
            default=False,
            style=custom_style
        ).ask()

        min_distance = None
        if use_min_distance:
            min_distance_str = questionary.text(
                "Enter minimum distance threshold:",
                style=custom_style
            ).ask()
            try:
                min_distance = float(min_distance_str)
            except:
                self.console.print("[yellow]Invalid distance value, ignoring threshold[/yellow]")
                min_distance = None

        # Step 6: Output directory
        self.console.print("\n[bold cyan]═══ Step 6: Output Location ═══[/bold cyan]\n")
        output_dir = questionary.text(
            "Output directory:",
            default="results",
            style=custom_style
        ).ask()

        # Create output directory
        Path(output_dir).mkdir(parents=True, exist_ok=True)

        # Configuration summary
        config = {
            'reference_sheet': reference_sheet,
            'nearby_sheets': nearby_sheets,
            'specific_date': specific_date,
            'power': power,
            'min_distance': min_distance,
            'output_dir': output_dir
        }

        self.console.print("\n")
        self.display_summary(config)

        # Confirm
        if not questionary.confirm("\nProceed with analysis?", default=True, style=custom_style).ask():
            self.console.print("[bold red]Analysis cancelled.[/bold red]")
            return

        # Run the analysis
        self.console.clear()
        self.show_banner()
        self.console.print("\n[bold cyan]═══ Running Analysis ═══[/bold cyan]\n")

        try:
            # Check if reference location has data for the selected date
            self.console.print("[bold cyan]Checking if data exists for the selected date...[/bold cyan]\n")
            try:
                self.monitor.get_cloud_cover_index(
                    sheet_name=reference_sheet,
                    specific_date=specific_date,
                    export_image=False
                )
                has_actual_data = True
            except ValueError:
                has_actual_data = False
                self.console.print(f"[bold yellow]⚠ No actual data found for {reference_sheet} on {specific_date}[/bold yellow]")
                self.console.print("[bold yellow]Will show only the estimated generation profile[/bold yellow]\n")

            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                BarColumn(),
                console=self.console
            ) as progress:

                # Calculate estimated generation profile
                task1 = progress.add_task("[cyan]Calculating estimated generation profile...", total=100)
                estimated_results = self.comparator.calculate_estimated_generation_profile(
                    reference_sheet=reference_sheet,
                    nearby_sheets=nearby_sheets,
                    specific_date=specific_date,
                    power=power,
                    min_distance=min_distance
                )
                progress.update(task1, advance=100)

                actual_results = None
                comparison = None

                # Only calculate actual generation profile if data exists
                if has_actual_data:
                    # Calculate actual generation profile
                    task2 = progress.add_task("[cyan]Calculating actual generation profile...", total=100)
                    actual_results = self.comparator.calculate_actual_generation_profile(
                        reference_sheet=reference_sheet,
                        specific_date=specific_date
                    )
                    progress.update(task2, advance=100)

                    # Compare profiles
                    task3 = progress.add_task("[cyan]Comparing profiles...", total=100)
                    comparison = self.comparator.compare_generation_profiles(
                        estimated_results,
                        actual_results
                    )
                    progress.update(task3, advance=100)

            # Display results only if comparison is available
            if comparison:
                self.console.print("\n")
                self.display_results(comparison)

            # Generate visualizations
            self.console.print("\n[bold cyan]═══ Generating Visualizations ═══[/bold cyan]\n")

            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=self.console
            ) as progress:

                # 1. Weighted cloud cover plot
                task = progress.add_task("[cyan]Generating weighted cloud cover visualization...")
                weighted_plot_path = os.path.join(output_dir, f"weighted_cloud_cover_{reference_sheet}_{specific_date.replace('/', '-')}.png")
                self.weighted_calculator.plot_results(
                    estimated_results['cloud_cover_details'],
                    output_path=weighted_plot_path
                )
                progress.update(task, completed=True)

                # 2. Estimated generation profile plot
                task = progress.add_task("[cyan]Generating estimated generation profile visualization...")
                estimated_plot_path = os.path.join(output_dir, f"estimated_generation_{reference_sheet}_{specific_date.replace('/', '-')}.png")
                self.comparator.plot_estimated_generation_profile(
                    estimated_results,
                    output_path=estimated_plot_path
                )
                progress.update(task, completed=True)

                # 3. Comparison plot (only if data exists)
                comparison_plot_path = None
                if comparison:
                    task = progress.add_task("[cyan]Generating comparison visualization...")
                    comparison_plot_path = os.path.join(output_dir, f"comparison_{reference_sheet}_{specific_date.replace('/', '-')}.png")
                    self.comparator.plot_comparison(
                        comparison,
                        output_path=comparison_plot_path
                    )
                    progress.update(task, completed=True)

            # Display images one by one
            self.console.clear()
            self.show_banner()
            self.console.print("\n[bold cyan]═══ Viewing Results ═══[/bold cyan]\n")

            self.show_image_info(
                weighted_plot_path,
                "1/2: Weighted Cloud Cover Index",
                "This shows how cloud cover is calculated from nearby accounts using inverse distance weighting."
            )

            self.show_image_info(
                estimated_plot_path,
                "2/2: Estimated Generation Profile",
                "This shows the estimated generation based on weighted cloud cover and ceiling curve."
            )

            if comparison_plot_path:
                self.show_image_info(
                    comparison_plot_path,
                    "3/3: Generation Profile Comparison",
                    "This compares estimated vs actual generation with comprehensive error analysis."
                )

            # Success message
            self.console.print("\n")
            files_generated = [
                f"  • {os.path.basename(weighted_plot_path)}",
                f"  • {os.path.basename(estimated_plot_path)}"
            ]
            if comparison_plot_path:
                files_generated.append(f"  • {os.path.basename(comparison_plot_path)}")

            self.show_panel(
                f"[bold green]✓ Analysis Complete![/bold green]\n\n"
                f"All results saved to: [cyan]{output_dir}/[/cyan]\n\n"
                f"Files generated:\n"
                f"{chr(10).join(files_generated)}",
                "Success",
                "green"
            )

        except Exception as e:
            self.console.print(f"\n[bold red]✗ Error during analysis: {e}[/bold red]")
            import traceback
            self.console.print(traceback.format_exc())

    def run_quick_mode(self):
        """Run analysis with minimal prompts using defaults"""
        self.console.clear()
        self.show_banner()

        # Use default values
        config = self.quick_run_config

        self.show_panel(
            "[bold]Running with default settings...[/bold]",
            "Quick Mode",
            "yellow"
        )

        self.display_summary(config)

        if not questionary.confirm("\nProceed with quick analysis?", default=True, style=custom_style).ask():
            self.console.print("[bold red]Analysis cancelled.[/bold red]")
            return

        Path(config['output_dir']).mkdir(parents=True, exist_ok=True)

        try:
            # Check if reference location has data for the selected date
            self.console.print("[bold cyan]Checking if data exists for the selected date...[/bold cyan]\n")
            try:
                self.monitor.get_cloud_cover_index(
                    sheet_name=config['reference_sheet'],
                    specific_date=config['specific_date'],
                    export_image=False
                )
                has_actual_data = True
            except ValueError:
                has_actual_data = False
                self.console.print(f"[bold yellow]⚠ No actual data found for {config['reference_sheet']} on {config['specific_date']}[/bold yellow]")
                self.console.print("[bold yellow]Will show only the estimated generation profile[/bold yellow]\n")

            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                BarColumn(),
                console=self.console
            ) as progress:

                task = progress.add_task("[cyan]Calculating profiles...", total=100)

                estimated_results = self.comparator.calculate_estimated_generation_profile(
                    reference_sheet=config['reference_sheet'],
                    nearby_sheets=config['nearby_sheets'],
                    specific_date=config['specific_date'],
                    power=config['power']
                )
                progress.update(task, advance=33)

                actual_results = None
                comparison = None

                if has_actual_data:
                    actual_results = self.comparator.calculate_actual_generation_profile(
                        reference_sheet=config['reference_sheet'],
                        specific_date=config['specific_date']
                    )
                    progress.update(task, advance=33)

                    comparison = self.comparator.compare_generation_profiles(
                        estimated_results,
                        actual_results
                    )
                    progress.update(task, advance=34)
                else:
                    progress.update(task, advance=67)

            # Display results only if comparison is available
            if comparison:
                self.console.print("\n")
                self.display_results(comparison)

            # Generate plots
            total_plots = 3 if comparison else 2
            with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), console=self.console) as progress:
                task = progress.add_task("[cyan]Generating visualizations...", total=total_plots)

                weighted_plot_path = os.path.join(config['output_dir'], "weighted_cloud_cover.png")
                self.weighted_calculator.plot_results(
                    estimated_results['cloud_cover_details'],
                    output_path=weighted_plot_path
                )
                progress.update(task, advance=1)

                estimated_plot_path = os.path.join(config['output_dir'], "estimated_generation.png")
                self.comparator.plot_estimated_generation_profile(
                    estimated_results,
                    output_path=estimated_plot_path
                )
                progress.update(task, advance=1)

                comparison_plot_path = None
                if comparison:
                    comparison_plot_path = os.path.join(config['output_dir'], "comparison.png")
                    self.comparator.plot_comparison(
                        comparison,
                        output_path=comparison_plot_path
                    )
                    progress.update(task, advance=1)

            self.console.print("\n")
            files_message = "Files generated: weighted_cloud_cover.png, estimated_generation.png"
            if comparison_plot_path:
                files_message += ", comparison.png"

            self.show_panel(
                f"[bold green]✓ Quick analysis complete![/bold green]\n\n"
                f"Results saved to: [cyan]{config['output_dir']}/[/cyan]\n\n"
                f"{files_message}",
                "Success",
                "green"
            )

        except Exception as e:
            self.console.print(f"\n[bold red]✗ Error: {e}[/bold red]")
            import traceback
            self.console.print(traceback.format_exc())

    def run_estimated_profile_only_mode(self):
        """Calculate estimated generation profile for a custom location without reference account"""
        self.console.clear()
        self.show_banner()

        self.show_panel(
            "[bold]Calculate estimated generation profile for any location.[/bold]\n\n"
            "You'll provide geographic coordinates and nearby accounts for estimation.",
            "Estimated Profile Only",
            "cyan"
        )

        # Step 1: Get target coordinates
        self.console.print("\n[bold cyan]═══ Step 1: Target Location Coordinates ═══[/bold cyan]\n")

        latitude_str = questionary.text(
            "Enter latitude (decimal format, e.g., 40.7128):",
            style=custom_style
        ).ask()

        try:
            target_lat = float(latitude_str)
        except:
            self.console.print("[bold red]Invalid latitude value.[/bold red]")
            return

        longitude_str = questionary.text(
            "Enter longitude (decimal format, e.g., -74.0060):",
            style=custom_style
        ).ask()

        try:
            target_lon = float(longitude_str)
        except:
            self.console.print("[bold red]Invalid longitude value.[/bold red]")
            return

        self.console.print(f"\n[bold green]✓ Target Location: ({target_lat:.6f}, {target_lon:.6f})[/bold green]\n")

        # Step 2: Display available accounts
        self.console.print("\n[bold cyan]═══ Step 2: Available Accounts ═══[/bold cyan]\n")
        sheet_names = self.display_available_accounts()

        # Step 3: Get nearby accounts
        self.console.print("\n[bold cyan]═══ Step 3: Select Nearby Accounts ═══[/bold cyan]\n")
        self.console.print("[italic]Select accounts geographically close to the target location.[/italic]\n")

        nearby_sheets = searchable_checkbox(
            "Select nearby accounts:",
            choices=sheet_names,
            custom_style=custom_style
        )

        if not nearby_sheets:
            self.console.print("[bold red]No accounts selected. Operation cancelled.[/bold red]")
            return

        self.display_nearby_accounts(nearby_sheets)

        # Step 4: Get date
        self.console.print("\n[bold cyan]═══ Step 4: Analysis Date ═══[/bold cyan]\n")
        specific_date = questionary.text(
            "Enter the date to analyze (YYYY-MM-DD):",
            default="2025-08-22",
            style=custom_style
        ).ask()

        # Step 5: Get parameters
        self.console.print("\n[bold cyan]═══ Step 5: Calculation Parameters ═══[/bold cyan]\n")

        power_str = questionary.text(
            "Power parameter for distance weighting:",
            default="1",
            style=custom_style
        ).ask()

        try:
            power = int(power_str)
        except:
            self.console.print("[yellow]Invalid power value, using default: 1[/yellow]")
            power = 1

        use_min_distance = questionary.confirm(
            "Use minimum distance threshold?",
            default=False,
            style=custom_style
        ).ask()

        min_distance = None
        if use_min_distance:
            min_distance_str = questionary.text(
                "Enter minimum distance threshold:",
                style=custom_style
            ).ask()
            try:
                min_distance = float(min_distance_str)
            except:
                self.console.print("[yellow]Invalid distance value, ignoring threshold[/yellow]")
                min_distance = None

        # Step 6: Output directory
        self.console.print("\n[bold cyan]═══ Step 6: Output Location ═══[/bold cyan]\n")
        output_dir = questionary.text(
            "Output directory:",
            default="results",
            style=custom_style
        ).ask()

        # Create output directory
        Path(output_dir).mkdir(parents=True, exist_ok=True)

        # Configuration summary
        config = {
            'target_lat': target_lat,
            'target_lon': target_lon,
            'nearby_sheets': nearby_sheets,
            'specific_date': specific_date,
            'power': power,
            'min_distance': min_distance,
            'output_dir': output_dir
        }

        self.console.print("\n")
        summary_table = Table(box=box.DOUBLE_EDGE, show_header=False, padding=(0, 2))
        summary_table.add_column("Parameter", style="bold cyan")
        summary_table.add_column("Value", style="yellow")

        summary_table.add_row("Target Latitude", f"{config['target_lat']:.6f}")
        summary_table.add_row("Target Longitude", f"{config['target_lon']:.6f}")
        summary_table.add_row("Nearby Accounts", ", ".join(config['nearby_sheets']))
        summary_table.add_row("Analysis Date", config['specific_date'])
        summary_table.add_row("Power Parameter", str(config['power']))
        summary_table.add_row("Min Distance", str(config['min_distance']) if config['min_distance'] else "None")
        summary_table.add_row("Output Directory", config['output_dir'])

        self.console.print(Panel(summary_table, title="Analysis Configuration", border_style="bold green"))

        # Confirm
        if not questionary.confirm("\nProceed with estimated profile calculation?", default=True, style=custom_style).ask():
            self.console.print("[bold red]Analysis cancelled.[/bold red]")
            return

        # Run the analysis
        self.console.clear()
        self.show_banner()
        self.console.print("\n[bold cyan]═══ Running Analysis ═══[/bold cyan]\n")

        try:
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                BarColumn(),
                console=self.console
            ) as progress:

                # Calculate weighted cloud cover for the target location
                task1 = progress.add_task("[cyan]Calculating weighted cloud cover...", total=100)

                cloud_cover_results = self.weighted_calculator.calculate_weighted_cloud_cover(
                    sheet_names=nearby_sheets,
                    target_lat=target_lat,
                    target_lon=target_lon,
                    specific_date=specific_date,
                    power=power,
                    min_distance=min_distance
                )
                progress.update(task1, advance=100)

                # Prepare results
                task2 = progress.add_task("[cyan]Preparing estimated generation profile...", total=100)

                weighted_cloud_cover = cloud_cover_results['weighted_cloud_cover']

                # Create a result dictionary similar to estimated generation profile
                results = {
                    'weighted_cloud_cover': weighted_cloud_cover,
                    'cloud_cover_details': cloud_cover_results,
                    'target_location': {
                        'latitude': target_lat,
                        'longitude': target_lon
                    },
                    'date': specific_date,
                    'nearby_sheets': nearby_sheets,
                    'power': power
                }

                progress.update(task2, advance=100)

            # Display cloud cover statistics
            self.console.print("\n[bold cyan]═══ Estimated Generation Profile Results ═══[/bold cyan]\n")

            results_table = Table(title="Cloud Cover Analysis", box=box.ROUNDED, show_header=True, header_style="bold magenta")
            results_table.add_column("Metric", style="cyan", justify="left")
            results_table.add_column("Value", style="yellow", justify="right")

            results_table.add_row("Mean Cloud Cover Index", f"{weighted_cloud_cover.mean():.4f}")
            results_table.add_row("Max Cloud Cover Index", f"{weighted_cloud_cover.max():.4f}")
            results_table.add_row("Min Cloud Cover Index", f"{weighted_cloud_cover.min():.4f}")
            results_table.add_row("Accounts Used", str(len(cloud_cover_results['accounts_used'])))
            results_table.add_row("Target Location", f"({target_lat:.6f}, {target_lon:.6f})")
            results_table.add_row("Analysis Date", specific_date)

            self.console.print(results_table)

            # Generate visualizations
            self.console.print("\n[bold cyan]═══ Generating Visualizations ═══[/bold cyan]\n")

            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=self.console
            ) as progress:

                # Weighted cloud cover plot
                task = progress.add_task("[cyan]Generating weighted cloud cover visualization...")
                date_str = specific_date.replace('/', '-')
                weighted_plot_path = os.path.join(output_dir, f"weighted_cloud_cover_{date_str}.png")
                self.weighted_calculator.plot_results(
                    cloud_cover_results,
                    output_path=weighted_plot_path
                )
                progress.update(task, completed=True)

            # Display image
            self.console.clear()
            self.show_banner()
            self.console.print("\n[bold cyan]═══ Viewing Results ═══[/bold cyan]\n")

            self.show_image_info(
                weighted_plot_path,
                "Weighted Cloud Cover Index",
                "This shows the estimated cloud cover calculated from nearby accounts using inverse distance weighting."
            )

            # Success message
            self.console.print("\n")
            self.show_panel(
                f"[bold green]✓ Estimated profile calculation complete![/bold green]\n\n"
                f"All results saved to: [cyan]{output_dir}/[/cyan]\n\n"
                f"Files generated:\n"
                f"  • {os.path.basename(weighted_plot_path)}\n"
                f"\n[italic]Cloud Cover Statistics:[/italic]\n"
                f"  • Mean Index: {weighted_cloud_cover.mean():.4f}\n"
                f"  • Max Index: {weighted_cloud_cover.max():.4f}\n"
                f"  • Min Index: {weighted_cloud_cover.min():.4f}",
                "Success",
                "green"
            )

        except Exception as e:
            self.console.print(f"\n[bold red]✗ Error during analysis: {e}[/bold red]")
            import traceback
            self.console.print(traceback.format_exc())

    def main_menu(self):
        """Display main menu and handle user selection"""
        while True:
            self.console.clear()
            self.show_banner()

            choice = questionary.select(
                "What would you like to do?",
                choices=[
                    "Full Analysis (Interactive)",
                    "Quick Mode (Use defaults)",
                    "Estimated Profile Only (Custom Location)",
                    "View Available Accounts",
                    "Exit"
                ],
                style=custom_style
            ).ask()

            if choice == "Full Analysis (Interactive)":
                self.run_analysis_mode()
                Prompt.ask("\n[bold cyan]Press Enter to return to main menu[/bold cyan]")
            elif choice == "Quick Mode (Use defaults)":
                self.run_quick_mode()
                Prompt.ask("\n[bold cyan]Press Enter to return to main menu[/bold cyan]")
            elif choice == "Estimated Profile Only (Custom Location)":
                self.run_estimated_profile_only_mode()
                Prompt.ask("\n[bold cyan]Press Enter to return to main menu[/bold cyan]")
            elif choice == "View Available Accounts":
                self.console.clear()
                self.show_banner()
                self.display_available_accounts()
                Prompt.ask("\n[bold cyan]Press Enter to return to main menu[/bold cyan]")
            elif choice == "Exit":
                self.console.print("\n[bold green]Thank you for using Solar Monitor! ☀️[/bold green]\n")
                break


def main():
    """Main entry point"""
    tui = SolarMonitorTUI(excel_file="data/final111.xlsx", accounts_csv="data/HOUSE DEVICE MAPPING.csv")
    try:
        tui.main_menu()
    except KeyboardInterrupt:
        tui.console.print("\n\n[bold yellow]Interrupted by user. Exiting...[/bold yellow]")
    except Exception as e:
        tui.console.print(f"\n\n[bold red]Unexpected error: {e}[/bold red]")
        import traceback
        tui.console.print(traceback.format_exc())


if __name__ == "__main__":
    main()
