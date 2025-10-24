import pandas as pd

import numpy as np
import matplotlib
matplotlib.use('Agg')  # Use non-interactive backend for multiprocessing
import matplotlib.pyplot as plt
from solar_monitor import SolarMonitor
from weighted_cloud_cover import WeightedCloudCoverCalculator


class GenerationProfileComparator:
    """
    A class to calculate and compare estimated vs actual generation profiles.

    - Estimated: Uses weighted cloud cover index from nearby accounts
    - Actual: Uses actual cloud cover index from the reference account itself
    """

    def __init__(self, excel_file="dataset.xlsx", accounts_csv="account_location_mapping.csv"):
        """
        Initialize the calculator with data sources.

        Parameters:
        -----------
        excel_file : str, optional
            Path to the Excel file (default: "dataset.xlsx")
        accounts_csv : str, optional
            Path to the CSV file with account coordinates (default: "account_location_mapping.csv")
        """
        self.monitor = SolarMonitor(excel_file, accounts_csv)
        self.weighted_calculator = WeightedCloudCoverCalculator(excel_file, accounts_csv)
        self.excel_file = excel_file

    def calculate_estimated_generation_profile(self, reference_sheet, nearby_sheets, specific_date, power=2, min_distance=None):
        """
        Calculate the ESTIMATED generation profile for a specific location.

        The estimated generation profile is calculated by:
        1. Getting the ceiling curve for the reference location
        2. Calculating weighted cloud cover index using nearby accounts
        3. Multiplying ceiling curve by weighted cloud cover index

        Parameters:
        -----------
        reference_sheet : str
            The sheet name (account number) for which to calculate the generation profile.
            This provides the target location and ceiling curve.
        nearby_sheets : list
            List of nearby sheet names (account numbers) to use for weighted cloud cover calculation.
            Can include the reference_sheet itself.
        specific_date : str
            The specific date to analyze (format: 'YYYY-MM-DD', e.g., '8/6/2025')
        power : int, optional
            Power parameter for inverse distance weighting (default: 2)
        min_distance : float, optional
            Minimum distance threshold for weighted calculation (default: None)

        Returns:
        --------
        dict
            Dictionary containing:
            - 'generation_profile': pandas.Series with the calculated generation profile
            - 'ceiling_curve': pandas.Series with the ceiling curve
            - 'weighted_cloud_cover': pandas.Series with weighted cloud cover index
            - 'reference_location': dict with reference lat/lon and account number
            - 'date': the date analyzed
            - 'cloud_cover_details': detailed results from weighted cloud cover calculation

        Raises:
        -------
        ValueError
            If the reference sheet location is not found or data is invalid
        """
        print(f"{'='*70}")
        print(f"GENERATION PROFILE CALCULATION")
        print(f"{'='*70}\n")

        # Step 1: Get the location of the reference sheet
        reference_location = self.monitor.get_location(reference_sheet)

        if reference_location is None:
            raise ValueError(f"No location found for reference sheet '{reference_sheet}'")

        target_lat = reference_location['latitude']
        target_lon = reference_location['longitude']

        print(f"Reference Account: {reference_sheet}")
        print(f"Target Location: ({target_lat:.6f}, {target_lon:.6f})")
        print(f"Date: {specific_date}\n")

        # Step 2: Get the ceiling curve for the reference location
        print(f"Step 1: Getting ceiling curve for reference location...")
        ceiling_curve = self.monitor.get_ceiling_curve(
            reference_sheet,
            export_image=False
        )
        print(f"✓ Ceiling curve obtained: {len(ceiling_curve)} time points")
        print(f"  - Mean: {ceiling_curve.mean():.4f} kW")
        print(f"  - Max: {ceiling_curve.max():.4f} kW\n")

        # Step 3: Calculate weighted cloud cover index using nearby accounts
        print(f"Step 2: Calculating weighted cloud cover index...")
        print(f"Using {len(nearby_sheets)} nearby accounts: {nearby_sheets}\n")

        cloud_cover_results = self.weighted_calculator.calculate_weighted_cloud_cover(
            sheet_names=nearby_sheets,
            target_lat=target_lat,
            target_lon=target_lon,
            specific_date=specific_date,
            power=power,
            min_distance=min_distance
        )

        weighted_cloud_cover = cloud_cover_results['weighted_cloud_cover']
        print(f"\n✓ Weighted cloud cover calculated")
        print(f"  - Mean: {weighted_cloud_cover.mean():.4f}")
        print(f"  - Accounts used: {len(cloud_cover_results['accounts_used'])}\n")

        # Step 4: Calculate generation profile
        print(f"Step 3: Calculating generation profile...")
        print(f"  Formula: Generation Profile = Ceiling Curve × Weighted Cloud Cover\n")

        # Align the two series (they should have the same index, but just in case)
        aligned_ceiling = ceiling_curve.reindex(weighted_cloud_cover.index)
        generation_profile = aligned_ceiling * weighted_cloud_cover

        print(f"✓ Generation profile calculated")
        print(f"  - Mean generation: {generation_profile.mean():.4f} kW")
        print(f"  - Max generation: {generation_profile.max():.4f} kW")
        print(f"  - Total energy (sum): {generation_profile.sum():.4f} kWh\n")

        # Prepare results
        results = {
            'generation_profile': generation_profile,
            'ceiling_curve': ceiling_curve,
            'weighted_cloud_cover': weighted_cloud_cover,
            'reference_location': {
                'account_no': reference_sheet,
                'latitude': target_lat,
                'longitude': target_lon
            },
            'date': specific_date,
            'cloud_cover_details': cloud_cover_results,
            'power': power,
            'nearby_sheets': nearby_sheets
        }

        return results

    def calculate_actual_generation_profile(self, reference_sheet, specific_date):
        """
        Calculate the ACTUAL generation profile for a specific location.

        The actual generation profile is calculated by:
        1. Getting the ceiling curve for the reference location
        2. Getting the actual cloud cover index for the reference account
        3. Multiplying ceiling curve by actual cloud cover index

        Parameters:
        -----------
        reference_sheet : str
            The sheet name (account number) for which to calculate the generation profile.
        specific_date : str
            The specific date to analyze (format: 'YYYY-MM-DD', e.g., '8/6/2025')

        Returns:
        --------
        dict
            Dictionary containing:
            - 'generation_profile': pandas.Series with the actual generation profile
            - 'ceiling_curve': pandas.Series with the ceiling curve
            - 'actual_cloud_cover': pandas.Series with actual cloud cover index
            - 'reference_location': dict with reference lat/lon and account number
            - 'date': the date analyzed

        Raises:
        -------
        ValueError
            If the reference sheet location is not found or data is invalid
        """
        print(f"{'='*70}")
        print(f"ACTUAL GENERATION PROFILE CALCULATION")
        print(f"{'='*70}\n")

        # Step 1: Get the location of the reference sheet
        reference_location = self.monitor.get_location(reference_sheet)

        if reference_location is None:
            raise ValueError(f"No location found for reference sheet '{reference_sheet}'")

        target_lat = reference_location['latitude']
        target_lon = reference_location['longitude']

        print(f"Reference Account: {reference_sheet}")
        print(f"Location: ({target_lat:.6f}, {target_lon:.6f})")
        print(f"Date: {specific_date}\n")

        # Step 2: Get the ceiling curve for the reference location
        print(f"Step 1: Getting ceiling curve for reference location...")
        ceiling_curve = self.monitor.get_ceiling_curve(
            reference_sheet,
            export_image=False
        )
        print(f"✓ Ceiling curve obtained: {len(ceiling_curve)} time points")
        print(f"  - Mean: {ceiling_curve.mean():.4f} kW")
        print(f"  - Max: {ceiling_curve.max():.4f} kW\n")

        # Step 3: Get the actual cloud cover index for this account
        print(f"Step 2: Getting actual cloud cover index...")
        actual_cloud_cover = self.monitor.get_cloud_cover_index(
            reference_sheet,
            specific_date=specific_date,
            export_image=False
        )
        print(f"✓ Actual cloud cover obtained")
        print(f"  - Mean: {actual_cloud_cover.mean():.4f}\n")

        # Step 4: Calculate actual generation profile
        print(f"Step 3: Calculating actual generation profile...")
        print(f"  Formula: Generation Profile = Ceiling Curve × Actual Cloud Cover\n")

        # Align the two series
        aligned_ceiling = ceiling_curve.reindex(actual_cloud_cover.index)
        actual_generation_profile = aligned_ceiling * actual_cloud_cover

        print(f"✓ Actual generation profile calculated")
        print(f"  - Mean generation: {actual_generation_profile.mean():.4f} kW")
        print(f"  - Max generation: {actual_generation_profile.max():.4f} kW")
        print(f"  - Total energy (sum): {actual_generation_profile.sum():.4f} kWh\n")

        # Prepare results
        results = {
            'generation_profile': actual_generation_profile,
            'ceiling_curve': ceiling_curve,
            'actual_cloud_cover': actual_cloud_cover,
            'reference_location': {
                'account_no': reference_sheet,
                'latitude': target_lat,
                'longitude': target_lon
            },
            'date': specific_date
        }

        return results

    def compare_generation_profiles(self, estimated_results, actual_results):
        """
        Compare estimated and actual generation profiles.

        Parameters:
        -----------
        estimated_results : dict
            Results from calculate_estimated_generation_profile
        actual_results : dict
            Results from calculate_actual_generation_profile

        Returns:
        --------
        dict
            Dictionary containing comparison metrics and both profiles
        """
        estimated_gen = estimated_results['generation_profile']
        actual_gen = actual_results['generation_profile']

        # Align the series
        aligned_estimated = estimated_gen.reindex(actual_gen.index)
        aligned_actual = actual_gen

        # Calculate error (difference)
        error = aligned_estimated - aligned_actual

        # Calculate error metrics
        mae = np.abs(error).mean()  # Mean Absolute Error
        rmse = np.sqrt((error ** 2).mean())  # Root Mean Square Error
        mape = (np.abs(error / aligned_actual).replace([np.inf, -np.inf], np.nan).mean()) * 100  # Mean Absolute Percentage Error
        total_error = error.sum()  # Total energy error
        relative_error = (total_error / aligned_actual.sum()) * 100  # Relative error percentage

        comparison = {
            'estimated_profile': estimated_gen,
            'actual_profile': actual_gen,
            'error': error,
            'estimated_total': estimated_gen.sum(),
            'actual_total': actual_gen.sum(),
            'estimated_results': estimated_results,
            'actual_results': actual_results,
            # Error metrics
            'mae': mae,  # Mean Absolute Error (kW)
            'rmse': rmse,  # Root Mean Square Error (kW)
            'mape': mape,  # Mean Absolute Percentage Error (%)
            'total_error': total_error,  # Total energy error (kWh)
            'relative_error': relative_error  # Relative error (%)
        }

        return comparison

    def plot_comparison(self, comparison, output_path="generation_profile_comparison.png"):
        """
        Plot both estimated and actual generation profiles along with error plot.

        Parameters:
        -----------
        comparison : dict
            Results from compare_generation_profiles
        output_path : str, optional
            Path to save the plot
        """
        fig = plt.figure(figsize=(16, 10))

        # Create a 2x1 grid of subplots (vertical alignment)
        gs = fig.add_gridspec(2, 1, hspace=0.4, wspace=0.3)

        estimated_gen = comparison['estimated_profile']
        actual_gen = comparison['actual_profile']
        error = comparison['error']
        estimated_total = comparison['estimated_total']
        actual_total = comparison['actual_total']

        # Use the same index for both plots - use actual generation index as reference
        # This ensures both x-axes are aligned
        common_index = actual_gen.index

        # Subplot 1: Generation Profile Comparison (top)
        ax1 = fig.add_subplot(gs[0, 0])

        # Plot actual generation profile using numeric positions
        ax1.fill_between(range(len(common_index)),
                        actual_gen.values,
                        alpha=0.2, color='blue', label='Actual Generation Profile (Area)')
        ax1.plot(range(len(common_index)),
                actual_gen.values,
                color='blue', linewidth=2,
                label='Actual Generation Profile')

        # Plot estimated generation profile aligned to common index using numeric positions
        estimated_gen_aligned = estimated_gen.reindex(common_index)
        ax1.fill_between(range(len(common_index)),
                        estimated_gen_aligned.values,
                        alpha=0.2, color='green', label='Estimated Generation Profile (Area)')
        ax1.plot(range(len(common_index)),
                estimated_gen_aligned.values,
                color='green', linewidth=2, linestyle='--',
                label='Estimated Generation Profile')

        # Add totals inside the graph
        totals_text = (f'Actual Total: {actual_total:.2f} kWh\n'
                      f'Estimated Total: {estimated_total:.2f} kWh')

        ax1.text(0.02, 0.98,
                totals_text,
                transform=ax1.transAxes,
                fontsize=11,
                verticalalignment='top',
                horizontalalignment='left',
                bbox=dict(boxstyle='round', facecolor='lightyellow', alpha=0.9, edgecolor='black', linewidth=1))

        ax1.set_xlabel('Time', fontsize=12)
        ax1.set_ylabel('Power (kW)', fontsize=12)
        ax1.set_title(f'Generation Profile Comparison\n' +
                     f"Account: {comparison['actual_results']['reference_location']['account_no']}, " +
                     f"Date: {comparison['actual_results']['date']}",
                     fontsize=13, fontweight='bold')
        ax1.legend(loc='upper right', fontsize=10)
        ax1.grid(True, alpha=0.3)

        # Set x-axis ticks and labels to match common_index
        step = max(1, len(common_index) // 26)  # Show ~26 ticks max
        tick_positions = range(0, len(common_index), step)
        tick_labels = [common_index[i] if i < len(common_index) else '' for i in tick_positions]
        ax1.set_xticks(tick_positions)
        ax1.set_xticklabels(tick_labels, rotation=45, ha='right')

        # Subplot 2: Error Plot (bottom)
        ax2 = fig.add_subplot(gs[1, 0])

        # Align error to common index
        error_aligned = error.reindex(common_index)

        # Plot error (estimated - actual) using numeric positions
        # Use interpolate=True to ensure proper coloring at transitions
        ax2.fill_between(range(len(common_index)),
                        error_aligned.values,
                        0,
                        where=(error_aligned.values >= 0),
                        alpha=0.3, color='red', label='Overestimation',
                        interpolate=True)
        ax2.fill_between(range(len(common_index)),
                        error_aligned.values,
                        0,
                        where=(error_aligned.values < 0),
                        alpha=0.3, color='orange', label='Underestimation',
                        interpolate=True)
        ax2.plot(range(len(common_index)),
                error_aligned.values,
                color='darkred', linewidth=2,
                label='Error (Estimated - Actual)')

        # Add zero line
        ax2.axhline(y=0, color='black', linestyle='-', linewidth=0.5, alpha=0.5)

        # Add error metrics inside the error plot
        metrics_text = (f'Total Error: {comparison["total_error"]:.2f} kWh ({comparison["relative_error"]:.2f}%)\n'
                       f'MAE: {comparison["mae"]:.4f} kW\n'
                       f'RMSE: {comparison["rmse"]:.4f} kW\n'
                       f'MAPE: {comparison["mape"]:.2f}%')

        ax2.text(0.02, 0.98,
                metrics_text,
                transform=ax2.transAxes,
                fontsize=11,
                verticalalignment='top',
                horizontalalignment='left',
                bbox=dict(boxstyle='round', facecolor='lightyellow', alpha=0.9, edgecolor='black', linewidth=1))

        ax2.set_xlabel('Time', fontsize=12)
        ax2.set_ylabel('Error (kW)', fontsize=12)
        ax2.set_title('Generation Profile Error (Estimated - Actual)',
                     fontsize=13, fontweight='bold')
        ax2.legend(loc='upper right', fontsize=10)
        ax2.grid(True, alpha=0.3)

        # Set x-axis ticks and labels to match common_index
        ax2.set_xticks(tick_positions)
        ax2.set_xticklabels(tick_labels, rotation=45, ha='right')

        plt.tight_layout()
        plt.savefig(output_path, dpi=300, bbox_inches='tight')
        print(f"✓ Comparison plot saved to: {output_path}\n")
        plt.close()

    def plot_estimated_generation_profile(self, results, output_path="estimated_generation_profile_plot.png"):
        """
        Create comprehensive visualizations of the estimated generation profile.

        Parameters:
        -----------
        results : dict
            Results dictionary from calculate_generation_profile
        output_path : str, optional
            Path to save the plot image (default: "estimated_generation_profile_plot.png")
        """
        fig = plt.figure(figsize=(16, 10))

        # Create a 2x1 grid of subplots (vertical alignment)
        # Increase hspace to prevent overlap between legend and title
        gs = fig.add_gridspec(2, 1, hspace=0.4, wspace=0.3)

        # Use the same index for both plots - use generation profile index as reference
        # This ensures both x-axes are aligned
        common_index = results['generation_profile'].index

        # Subplot 1: Weighted Cloud Cover Index (top)
        ax1 = fig.add_subplot(gs[0, 0])

        # Align weighted cloud cover to common index
        weighted_cloud_cover_aligned = results['weighted_cloud_cover'].reindex(common_index)

        # Plot individual account cloud covers using numeric positions
        for account in results['cloud_cover_details']['accounts_used']:
            cloud_cover = results['cloud_cover_details']['cloud_cover_data'][account]
            weight = results['cloud_cover_details']['weights'][account]
            cloud_cover_aligned = cloud_cover.reindex(common_index)
            ax1.plot(range(len(common_index)), cloud_cover_aligned.values,
                    alpha=0.3, linewidth=1, label=f"{account} (w={weight:.3f})")

        # Plot weighted average using numeric positions
        ax1.plot(range(len(common_index)),
                weighted_cloud_cover_aligned.values,
                color='blue', linewidth=3, label='Weighted Avg Cloud Cover', zorder=10)

        ax1.set_xlabel('Time', fontsize=12)
        ax1.set_ylabel('Cloud Cover Index', fontsize=12)
        ax1.set_title('Weighted Cloud Cover Index\n(Used for Generation Calculation)',
                     fontsize=13, fontweight='bold')
        ax1.legend(loc='upper right', fontsize=8)
        ax1.grid(True, alpha=0.3)
        ax1.set_ylim(0, 1.1)

        # Set x-axis ticks and labels to match common_index
        step = max(1, len(common_index) // 26)  # Show ~26 ticks max
        tick_positions = range(0, len(common_index), step)
        tick_labels = [common_index[i] if i < len(common_index) else '' for i in tick_positions]
        ax1.set_xticks(tick_positions)
        ax1.set_xticklabels(tick_labels, rotation=45, ha='right')

        # Subplot 2: Estimated Generation Profile (bottom)
        ax2 = fig.add_subplot(gs[1, 0])

        # Align ceiling curve to the same common index
        ceiling_curve_aligned = results['ceiling_curve'].reindex(common_index)

        ax2.fill_between(range(len(common_index)),
                        results['generation_profile'].values,
                        alpha=0.3, color='green', label='Estimated Generation Profile (Area)')
        ax2.plot(range(len(common_index)),
                results['generation_profile'].values,
                color='darkgreen', linewidth=2,
                label='Estimated Generation Profile')
        ax2.plot(range(len(common_index)),
                ceiling_curve_aligned.values,
                color='red', linewidth=2, linestyle='--', alpha=0.7,
                label='Ceiling Curve')

        ax2.set_xlabel('Time', fontsize=12)
        ax2.set_ylabel('Power (kW)', fontsize=12)
        ax2.set_title(f'Estimated Generation Profile vs Ceiling Curve\n' +
                     f"Account: {results['reference_location']['account_no']}, Date: {results['date']}",
                     fontsize=13, fontweight='bold')
        ax2.legend(loc='upper right', fontsize=10)
        ax2.grid(True, alpha=0.3)

        # Set x-axis ticks and labels to match common_index
        step = max(1, len(common_index) // 26)  # Show ~26 ticks max
        tick_positions = range(0, len(common_index), step)
        tick_labels = [common_index[i] if i < len(common_index) else '' for i in tick_positions]
        ax2.set_xticks(tick_positions)
        ax2.set_xticklabels(tick_labels, rotation=45, ha='right')

        plt.tight_layout()
        plt.savefig(output_path, dpi=300, bbox_inches='tight')
        print(f"✓ Plot saved to: {output_path}\n")
        plt.close()

    def export_generation_profile(self, results, output_path="generation_profile.csv"):
        """
        Export the generation profile to a CSV file.

        Parameters:
        -----------
        results : dict
            Results dictionary from calculate_generation_profile
        output_path : str, optional
            Path to save the CSV file (default: "generation_profile.csv")
        """
        # Create a DataFrame with all relevant data
        df = pd.DataFrame({
            'Time': results['generation_profile'].index,
            'Generation_Profile_kW': results['generation_profile'].values,
            'Ceiling_Curve_kW': results['ceiling_curve'].values,
            'Cloud_Cover_Index': results['weighted_cloud_cover'].values
        })

        df.to_csv(output_path, index=False)
        print(f"✓ Generation profile data exported to: {output_path}\n")


# Example usage:
if __name__ == "__main__":
    # Initialize comparator
    comparator = GenerationProfileComparator()

    # Define the reference location (the account for which we want generation profile)
    reference_sheet = "303034105"

    # Define nearby accounts to use for weighted cloud cover calculation
    nearby_sheets = ["302223405", "303791906", "300504809", "302597702"]

    # Date to analyze
    specific_date = "2025-08-22"

    print(f"Calculating generation profiles for account: {reference_sheet}")
    print(f"Using {len(nearby_sheets)} nearby accounts for estimated profile\n")

    # Calculate estimated generation profile
    estimated_results = comparator.calculate_estimated_generation_profile(
        reference_sheet=reference_sheet,
        nearby_sheets=nearby_sheets,
        specific_date=specific_date,
        power=1
    )

    # Calculate actual generation profile
    actual_results = comparator.calculate_actual_generation_profile(
        reference_sheet=reference_sheet,
        specific_date=specific_date
    )

    # Compare the profiles
    comparison = comparator.compare_generation_profiles(estimated_results, actual_results)

    print(f"{'='*70}")
    print(f"COMPARISON SUMMARY")
    print(f"{'='*70}")
    print(f"Estimated Total Energy: {comparison['estimated_total']:.4f} kWh")
    print(f"Actual Total Energy:    {comparison['actual_total']:.4f} kWh")
    print(f"Difference:             {abs(comparison['estimated_total'] - comparison['actual_total']):.4f} kWh")
    print(f"{'='*70}\n")

    # Plot comparison
    comparator.plot_comparison(comparison)

    # Optionally plot individual profiles
    comparator.plot_estimated_generation_profile(estimated_results)
