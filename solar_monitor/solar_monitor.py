import pandas as pd
import matplotlib
matplotlib.use('Agg')  # Use non-interactive backend for multiprocessing
import matplotlib.pyplot as plt
from datetime import datetime
from data_preprocessor import preprocess_excel_data


class SolarMonitor:
    """
    A class for monitoring and analyzing solar export data from Excel files.
    """

    def __init__(self, excel_file="dataset.xlsx", accounts_csv="account_location_mapping.csv"):
        """
        Initialize the SolarMonitor with an Excel file.

        Parameters:
        -----------
        excel_file : str, optional
            Path to the Excel file (default: "dataset.xlsx")
        accounts_csv : str, optional
            Path to the CSV file with account coordinates (default: "account_location_mapping.csv")
        """
        self.excel_file = excel_file
        self.xls = pd.ExcelFile(excel_file)
        self.accounts_csv = accounts_csv
        self._accounts_df = None

    def _load_accounts_data(self):
        """
        Lazy load the accounts CSV data.
        """
        if self._accounts_df is None:
            self._accounts_df = pd.read_csv(self.accounts_csv)
            # Remove leading zeros and quotes from ACCOUNT_NO for matching
            self._accounts_df['ACCOUNT_NO'] = self._accounts_df['ACCOUNT_NO'].astype(str).str.strip('"').str.lstrip('0')

    def get_sheet_names(self):
        """
        Get list of all available sheet names in the Excel file.

        Returns:
        --------
        list
            List of sheet names
        """
        return self.xls.sheet_names

    def get_location(self, sheet_name):
        """
        Get the latitude and longitude for a given sheet (account).

        Parameters:
        -----------
        sheet_name : str
            The sheet name (account number) to look up

        Returns:
        --------
        dict or None
            Dictionary with 'latitude', 'longitude', and 'account_no' keys,
            or None if the account is not found

        Example:
        --------
        >>> monitor = SolarMonitor()
        >>> location = monitor.get_location("300460611")
        >>> print(location)
        {'account_no': '0300460611', 'latitude': 6.7881075, 'longitude': 79.8851574}
        """
        self._load_accounts_data()

        # Normalize the sheet name (remove leading zeros for matching)
        normalized_sheet = str(sheet_name).strip().lstrip('0')

        # Find the matching account
        match = self._accounts_df[self._accounts_df['ACCOUNT_NO'] == normalized_sheet]

        if match.empty:
            return None

        # Return the first match
        row = match.iloc[0]
        return {
            'account_no': row['ACCOUNT_NO'],
            'latitude': float(row['LAT']),
            'longitude': float(row['LON'])
        }

    def get_ceiling_curve(self, sheet_name, export_image=False, image_path=None):
        """
        Retrieve the ceiling curve (maximum export KW values per time) from an Excel sheet.

        Parameters:
        -----------
        sheet_name : str
            Name of the sheet to read from the Excel file
        export_image : bool, optional
            Whether to export the plot as an image (default: False)
        image_path : str, optional
            Path where the image should be saved. If None and export_image is True,
            defaults to "ceiling_curve_{sheet_name}.png"

        Returns:
        --------
        pandas.Series
            A Series with time strings as index and maximum export KW values as values
        """
        # Read and preprocess the Excel file
        df = pd.read_excel(self.excel_file, sheet_name=sheet_name)
        df = preprocess_excel_data(df)

        # Convert TIME column to time object
        df['TIME_OBJ'] = pd.to_datetime(df['TIME'], format='%H:%M:%S').dt.time

        # Convert DATE column to date object
        df['DATE_OBJ'] = pd.to_datetime(df['DATE'], format='mixed', dayfirst=False).dt.date

        # Sort by time
        df.sort_values(by='TIME_OBJ', inplace=True)

        # Calculate the ceiling curve (max value for each time across all dates)
        ceiling_curve = df.groupby('TIME_OBJ')['AVG._EXPORT_KW (kW)'].max()
        ceiling_curve.index = ceiling_curve.index.map(lambda t: t.strftime('%H:%M:%S'))

        # Smooth the ceiling curve using 5 point moving average
        ceiling_curve = ceiling_curve.rolling(window=5, center=True).mean()

        # Create visualization if requested
        if export_image:
            plt.figure(figsize=(12, 6))

            # Plot overlapping line charts for each date
            for date, group in df.groupby('DATE'):
                time_str = group['TIME_OBJ'].apply(lambda t: t.strftime('%H:%M:%S'))
                plt.plot(time_str, group['AVG._EXPORT_KW (kW)'], label=str(date), alpha=0.5)

            # Plot the ceiling curve
            plt.plot(ceiling_curve.index, ceiling_curve.values, color='red', linewidth=2,
                    label='Max EXPORT_KW (kW) per TIME (Ceiling Curve)')

            plt.xlabel('TIME')
            plt.ylabel('AVG._EXPORT_KW (kW)')
            plt.title(f'TIME vs EXPORT_KW (kW) - Sheet: {sheet_name}')
            plt.legend(loc='upper right', bbox_to_anchor=(1.36, 1))
            plt.xticks(rotation=90)
            plt.grid(True)
            plt.tight_layout()

            # Save the image
            if image_path is None:
                image_path = f"output/{sheet_name.replace(' ', '_')}/ceiling_curve.png"
            plt.savefig(image_path, dpi=300, bbox_inches='tight')
            print(f"Image saved to: {image_path}")

            plt.close()

        return ceiling_curve

    def get_cloud_cover_index(self, sheet_name, specific_date, export_image=False, image_path=None):
        """
        Calculate and retrieve the cloud cover index for a specific date.
        The cloud cover index is the ratio of actual export to the ceiling curve.

        Parameters:
        -----------
        sheet_name : str
            Name of the sheet to read from the Excel file
        specific_date : str
            The specific date to analyze (format: 'YYYY-MM-DD', e.g., '8/6/2025')
        export_image : bool, optional
            Whether to export the plot as an image (default: False)
        image_path : str, optional
            Path where the image should be saved. If None and export_image is True,
            defaults to "cloud_cover_{sheet_name}_{date}.png"

        Returns:
        --------
        pandas.Series
            A Series with time strings as index and cloud cover index values (ratio)
        """
        # Get the ceiling curve first
        ceiling_curve = self.get_ceiling_curve(sheet_name, export_image=False)

        # Read and preprocess the Excel file
        df = pd.read_excel(self.excel_file, sheet_name=sheet_name)
        df = preprocess_excel_data(df)

        # Convert TIME column to time object
        df['TIME_OBJ'] = pd.to_datetime(df['TIME'], format='%H:%M:%S').dt.time

        # Convert DATE column to date object
        df['DATE_OBJ'] = pd.to_datetime(df['DATE'], format='mixed', dayfirst=False).dt.date

        # Sort by time
        df.sort_values(by='TIME_OBJ', inplace=True)

        # Filter the dataframe for the specific date
        curve_for_date = df[df['DATE'] == specific_date]

        if curve_for_date.empty:
            raise ValueError(f"No data found for sheet: {sheet_name}, date: {specific_date}")

        # Extract time and export values
        current_curve_indexed = curve_for_date.set_index(
            curve_for_date['TIME_OBJ'].apply(lambda t: t.strftime('%H:%M:%S'))
        )['AVG._EXPORT_KW (kW)']

        # Calculate cloud cover index (ratio of current curve to ceiling curve)
        cloud_cover_index = current_curve_indexed / ceiling_curve

        # Create visualization if requested
        if export_image:
            plt.figure(figsize=(12, 6))
            plt.plot(cloud_cover_index.index, cloud_cover_index.values, marker='o')
            plt.xlabel('Time')
            plt.ylabel('Date-Specific Curve / Ceiling Curve')
            plt.title(f'Cloud Cover Index for {specific_date} (Sheet: {sheet_name})')
            plt.xticks(rotation=90)
            plt.tight_layout()
            plt.grid(True)
            plt.ylim(0, 1.1)  # Cloud cover index should be between 0 and 1

            # Save the image
            if image_path is None:
                date_str = specific_date.replace('/', '-')
                image_path = f"output/{sheet_name.replace(' ', '_')}/cloud_cover_index_{date_str}.png"
            plt.savefig(image_path, dpi=300, bbox_inches='tight')
            print(f"Image saved to: {image_path}")

            plt.close()

        return cloud_cover_index


# Example usage:
if __name__ == "__main__":
    # Initialize the monitor
    monitor = SolarMonitor("dataset.xlsx")

    # Get list of available sheets
    print("Available sheets:", monitor.get_sheet_names())

    # Get ceiling curve for a specific sheet
    if len(monitor.get_sheet_names()) > 1:
        # sheet_name = monitor.get_sheet_names()[1]
        sheet_name = "300460611"

        # Get location for this sheet
        location = monitor.get_location(sheet_name)
        if location:
            print(f"\nLocation for sheet '{sheet_name}':")
            print(f"  Account: {location['account_no']}")
            print(f"  Latitude: {location['latitude']}")
            print(f"  Longitude: {location['longitude']}")
        else:
            print(f"\nNo location found for sheet '{sheet_name}'")

        # Get ceiling curve
        ceiling = monitor.get_ceiling_curve(sheet_name, export_image=False)
        print(f"\nCeiling curve for '{sheet_name}' (first 10 values):")
        print(ceiling.head(10))

        # Get cloud cover index for a specific date
        cloud_index = monitor.get_cloud_cover_index(
            sheet_name,
            specific_date='2025-08-22',
            export_image=False
        )
        print(f"\nCloud cover index for 2025-08-22 (first 10 values):")
        print(cloud_index.head(10))
