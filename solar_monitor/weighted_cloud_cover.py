import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')  # Use non-interactive backend for multiprocessing
import matplotlib.pyplot as plt
from solar_monitor import SolarMonitor


class WeightedCloudCoverCalculator:
    """
    A class to calculate weighted average cloud cover index based on
    euclidean distance from a target location.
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
        self.excel_file = excel_file

    def calculate_euclidean_distance(self, lat1, lon1, lat2, lon2):
        """
        Calculate euclidean distance between two points.

        Parameters:
        -----------
        lat1, lon1 : float
            Coordinates of first point
        lat2, lon2 : float
            Coordinates of second point

        Returns:
        --------
        float
            Euclidean distance between the two points
        """
        return np.sqrt((lat2 - lat1)**2 + (lon2 - lon1)**2)

    def get_weight_from_distance(self, distance, power=2):
        """
        Convert distance to weight using inverse distance weighting.
        Closer points get higher weights.

        Parameters:
        -----------
        distance : float
            Distance value
        power : int, optional
            Power parameter for inverse distance weighting (default: 2)

        Returns:
        --------
        float
            Weight value (higher for closer points)
        """
        if distance == 0:
            return float('inf')  # Perfect match
        return 1 / (distance ** power)

    def calculate_weighted_cloud_cover(self, sheet_names, target_lat, target_lon,
                                     specific_date, power=2, min_distance=None):
        """
        Calculate weighted average cloud cover index for a target location
        based on cloud cover from nearby accounts.

        Parameters:
        -----------
        sheet_names : list
            List of sheet names (account numbers) to use for calculation
        target_lat : float
            Target latitude
        target_lon : float
            Target longitude
        specific_date : str
            The specific date to analyze (format: 'YYYY-MM-DD', e.g., '8/6/2025')
        power : int, optional
            Power parameter for inverse distance weighting (default: 2)
            Higher values give more weight to closer points
        min_distance : float, optional
            Minimum distance threshold. Accounts farther than this will be excluded.
            If None, all accounts are included.

        Returns:
        --------
        dict
            Dictionary containing:
            - 'weighted_cloud_cover': pandas.Series with weighted average cloud cover index
            - 'weights': dict of account weights
            - 'distances': dict of account distances
            - 'accounts_used': list of accounts actually used
            - 'target_location': dict with target lat/lon
            - 'date': the date analyzed

        Raises:
        -------
        ValueError
            If no valid accounts are found or no location data is available
        """
        results = {
            'target_location': {'latitude': target_lat, 'longitude': target_lon},
            'date': specific_date,
            'weights': {},
            'distances': {},
            'cloud_cover_data': {},
            'accounts_used': []
        }

        # Collect cloud cover indices and calculate distances
        valid_accounts = []
        distances = []
        cloud_covers = []

        for sheet_name in sheet_names:
            try:
                # Get location for this account
                location = self.monitor.get_location(sheet_name)

                if location is None:
                    print(f"Warning: No location found for sheet '{sheet_name}', skipping...")
                    continue

                # Calculate distance to target
                distance = self.calculate_euclidean_distance(
                    target_lat, target_lon,
                    location['latitude'], location['longitude']
                )

                # Skip if beyond minimum distance threshold
                if min_distance is not None and distance > min_distance:
                    print(f"Info: Sheet '{sheet_name}' is beyond min_distance ({distance:.6f} > {min_distance}), skipping...")
                    continue

                # Get cloud cover index for this account
                cloud_cover = self.monitor.get_cloud_cover_index(
                    sheet_name,
                    specific_date=specific_date,
                    export_image=False
                )

                # Skip if cloud cover data is all NaN
                if cloud_cover.isna().all():
                    print(f"Warning: Cloud cover data for sheet '{sheet_name}' is all NaN, skipping...")
                    continue

                # Store results
                valid_accounts.append(sheet_name)
                distances.append(distance)
                cloud_covers.append(cloud_cover)

                results['distances'][sheet_name] = distance
                results['cloud_cover_data'][sheet_name] = cloud_cover

                print(f"✓ Sheet '{sheet_name}': distance = {distance:.6f}, avg cloud cover = {cloud_cover.mean():.4f}")

            except Exception as e:
                print(f"Warning: Error processing sheet '{sheet_name}': {e}, skipping...")
                continue

        if len(valid_accounts) == 0:
            raise ValueError("No valid accounts found with location data and cloud cover information")

        # Calculate weights
        weights = []
        for distance in distances:
            weight = self.get_weight_from_distance(distance, power)
            weights.append(weight)

        # Normalize weights so they sum to 1
        total_weight = sum(weights)
        normalized_weights = [w / total_weight for w in weights]

        # Store normalized weights
        for account, norm_weight in zip(valid_accounts, normalized_weights):
            results['weights'][account] = norm_weight

        results['accounts_used'] = valid_accounts

        # Calculate weighted average cloud cover
        # All cloud cover series should have the same time index (duplicates already removed during preprocessing)
        time_index = cloud_covers[0].index

        weighted_cloud_cover = pd.Series(0.0, index=time_index)

        for cloud_cover, weight, account in zip(cloud_covers, normalized_weights, valid_accounts):
            # Align cloud cover to the common time index
            print(f"Processing account '{account}' for weighted average...")
            aligned_cloud_cover = cloud_cover.reindex(time_index, fill_value=np.nan)
            weighted_cloud_cover += aligned_cloud_cover * weight

        results['weighted_cloud_cover'] = weighted_cloud_cover

        return results

    def export_results_summary(self, results, output_path="weighted_cloud_cover_summary.txt"):
        """
        Export a summary of the weighted cloud cover calculation results.

        Parameters:
        -----------
        results : dict
            Results dictionary from calculate_weighted_cloud_cover
        output_path : str, optional
            Path to save the summary file
        """
        with open(output_path, 'w') as f:
            f.write("=" * 70 + "\n")
            f.write("WEIGHTED CLOUD COVER CALCULATION SUMMARY\n")
            f.write("=" * 70 + "\n\n")

            f.write(f"Target Location:\n")
            f.write(f"  Latitude:  {results['target_location']['latitude']}\n")
            f.write(f"  Longitude: {results['target_location']['longitude']}\n")
            f.write(f"  Date:      {results['date']}\n\n")

            f.write(f"Accounts Used: {len(results['accounts_used'])}\n\n")

            f.write("Account Details:\n")
            f.write("-" * 70 + "\n")
            f.write(f"{'Account':<15} {'Distance':<12} {'Weight':<12} {'Avg Cloud Cover':<15}\n")
            f.write("-" * 70 + "\n")

            for account in results['accounts_used']:
                distance = results['distances'][account]
                weight = results['weights'][account]
                avg_cc = results['cloud_cover_data'][account].mean()
                f.write(f"{account:<15} {distance:<12.6f} {weight:<12.6f} {avg_cc:<15.4f}\n")

            f.write("\n" + "=" * 70 + "\n")
            f.write(f"Weighted Average Cloud Cover Index:\n")
            f.write(f"  Mean:   {results['weighted_cloud_cover'].mean():.4f}\n")
            f.write(f"  Median: {results['weighted_cloud_cover'].median():.4f}\n")
            f.write(f"  Min:    {results['weighted_cloud_cover'].min():.4f}\n")
            f.write(f"  Max:    {results['weighted_cloud_cover'].max():.4f}\n")
            f.write("=" * 70 + "\n")

        print(f"\nSummary exported to: {output_path}")

    def plot_results(self, results, output_path="weighted_cloud_cover_plot.png"):
        """
        Create comprehensive visualizations of the weighted cloud cover results.

        Parameters:
        -----------
        results : dict
            Results dictionary from calculate_weighted_cloud_cover
        output_path : str, optional
            Path to save the plot image (default: "weighted_cloud_cover_plot.png")
        """
        fig = plt.figure(figsize=(16, 12))

        # Create a 2x2 grid of subplots
        gs = fig.add_gridspec(2, 2, hspace=0.3, wspace=0.3)

        # Subplot 1: Weighted Cloud Cover Index over Time
        ax1 = fig.add_subplot(gs[0, :])

        # Plot individual account cloud covers with transparency
        for account in results['accounts_used']:
            cloud_cover = results['cloud_cover_data'][account]
            weight = results['weights'][account]
            ax1.plot(cloud_cover.index, cloud_cover.values,
                    alpha=0.3, linewidth=1, label=f"{account} (w={weight:.3f})")

        # Plot weighted average with bold line
        ax1.plot(results['weighted_cloud_cover'].index,
                results['weighted_cloud_cover'].values,
                color='blue', linewidth=3, label='Weighted Average', zorder=10)

        ax1.set_xlabel('Time', fontsize=12)
        ax1.set_ylabel('Cloud Cover Index', fontsize=12)
        ax1.set_title(f'Weighted Cloud Cover Index for Target Location\n' +
                     f"Date: {results['date']}, " +
                     f"Target: ({results['target_location']['latitude']:.4f}, {results['target_location']['longitude']:.4f})",
                     fontsize=14, fontweight='bold')
        ax1.legend(loc='upper right', bbox_to_anchor=(1.15, 1), fontsize=8)
        ax1.grid(True, alpha=0.3)
        ax1.set_ylim(0, 1.1)

        # Rotate x-axis labels for better readability
        plt.setp(ax1.xaxis.get_majorticklabels(), rotation=45, ha='right')

        # Subplot 2: Account Weights Bar Chart
        ax2 = fig.add_subplot(gs[1, 0])

        accounts = list(results['weights'].keys())
        weights = list(results['weights'].values())
        colors = plt.cm.viridis(np.linspace(0, 1, len(accounts)))

        bars = ax2.barh(accounts, weights, color=colors)
        ax2.set_xlabel('Weight', fontsize=12)
        ax2.set_ylabel('Account', fontsize=12)
        ax2.set_title('Account Weights\n(Based on Distance)', fontsize=12, fontweight='bold')
        ax2.grid(True, alpha=0.3, axis='x')

        # Add value labels on bars
        for bar, weight in zip(bars, weights):
            ax2.text(weight, bar.get_y() + bar.get_height()/2,
                    f'{weight:.4f}',
                    ha='left', va='center', fontsize=9, fontweight='bold')

        # Subplot 3: Geographic Distribution of Accounts
        ax3 = fig.add_subplot(gs[1, 1])

        # Get locations for all accounts
        lats = []
        lons = []
        distances = [results['distances'][acc] for acc in accounts]
        weights_plot = [results['weights'][acc] for acc in accounts]

        for account in accounts:
            location = self.monitor.get_location(account)
            if location:
                lats.append(location['latitude'])
                lons.append(location['longitude'])

        # Target location
        target_lat = results['target_location']['latitude']
        target_lon = results['target_location']['longitude']

        # Plot accounts with size based on weight
        scatter = ax3.scatter(lons, lats,
                            s=[w*1000 for w in weights_plot],  # Size based on weight
                            c=distances,  # Color based on distance
                            cmap='YlOrRd_r',  # Yellow (close) to Red (far)
                            alpha=0.6,
                            edgecolors='black',
                            linewidth=1.5)

        # Plot target location
        ax3.scatter([target_lon], [target_lat],
                   s=300,
                   c='blue',
                   marker='*',
                   edgecolors='black',
                   linewidth=2,
                   zorder=10)

        # Add label to target location
        ax3.annotate('Target Location',
                    (target_lon, target_lat),
                    textcoords="offset points",
                    xytext=(5, 5),
                    ha='left',
                    fontsize=9,
                    fontweight='bold',
                    bbox=dict(boxstyle='round,pad=0.3', facecolor='lightblue', alpha=0.7))

        # Add account labels
        for i, account in enumerate(accounts):
            ax3.annotate(f"{account}\nw={weights_plot[i]:.3f}",
                        (lons[i], lats[i]),
                        textcoords="offset points",
                        xytext=(5, 5),
                        ha='left',
                        fontsize=8,
                        bbox=dict(boxstyle='round,pad=0.3', facecolor='yellow', alpha=0.3))

        # Add colorbar
        cbar = plt.colorbar(scatter, ax=ax3)
        cbar.set_label('Distance from Target', fontsize=10)

        ax3.set_xlabel('Longitude', fontsize=12)
        ax3.set_ylabel('Latitude', fontsize=12)
        ax3.set_title('Geographic Distribution of Accounts\n(Marker size = Weight)',
                     fontsize=12, fontweight='bold')
        ax3.grid(True, alpha=0.3)

        plt.tight_layout()
        plt.savefig(output_path, dpi=300, bbox_inches='tight')
        print(f"Plot saved to: {output_path}")
        plt.close()


# Example usage:
if __name__ == "__main__":
    # Initialize calculator
    calculator = WeightedCloudCoverCalculator()

    # Example: Calculate weighted cloud cover for a target location
    # Using some nearby accounts
    sheet_names = ["302223405", "303791906", "300504809", "302597702"]
    sheet_names = ['300096808', '300460611', '300504809', '300620210', '300793306', '301345704', '301476208', '301602906']
   
    # Target location (somewhere in the area) (6.7878285,79.8942444)
    target_lat = 6.7878285
    target_lon = 79.8942444

    # Date to analyze
    specific_date = "2025-08-22"

    print(f"Calculating weighted cloud cover for location ({target_lat}, {target_lon})")
    print(f"Date: {specific_date}")
    print(f"Using {len(sheet_names)} accounts\n")

    # Calculate weighted cloud cover
    results = calculator.calculate_weighted_cloud_cover(
        sheet_names=sheet_names,
        target_lat=target_lat,
        target_lon=target_lon,
        specific_date=specific_date,
        power=1
    )

    print(f"\n{'='*60}")
    print(f"Results:")
    print(f"{'='*60}")
    print(f"Accounts used: {len(results['accounts_used'])}")
    print(f"Weighted average cloud cover index (mean): {results['weighted_cloud_cover'].mean():.4f}")
    print(f"\nFirst 10 time points:")
    print(results['weighted_cloud_cover'].head(10))

    # Export summary
    calculator.export_results_summary(results)

    # Plot results
    calculator.plot_results(results)
