import os
import sys
import pandas as pd
from solar_monitor import SolarMonitor
from data_preprocessor import preprocess_excel_data
from concurrent.futures import ProcessPoolExecutor, as_completed
from functools import partial
import multiprocessing
import traceback


def process_cloud_cover_date(args):
    """
    Process a single date for cloud cover index generation.

    Parameters:
    -----------
    args : tuple
        (excel_file, sheet_name, date)

    Returns:
    --------
    tuple : (date, success, avg_value, error_message)
    """
    excel_file, sheet_name, date = args
    try:
        monitor = SolarMonitor(excel_file)
        cloud_index = monitor.get_cloud_cover_index(
            sheet_name,
            specific_date=date,
            export_image=True
        )
        return (date, True, cloud_index.mean(), None)
    except Exception as e:
        return (date, False, None, str(e))


def process_sheet(args):
    """
    Process a single sheet: generate ceiling curve and all cloud cover indices.

    Parameters:
    -----------
    args : tuple
        (excel_file, sheet_name, max_workers)

    Returns:
    --------
    dict : Processing results for the sheet
    """
    excel_file, sheet_name, max_workers = args

    results = {
        'sheet_name': sheet_name,
        'ceiling_success': False,
        'dates_processed': 0,
        'dates_success': 0,
        'dates_failed': 0,
        'error': None
    }

    try:
        # Create output directory for this sheet
        output_dir = f"output/{sheet_name.replace(' ', '_')}"
        os.makedirs(output_dir, exist_ok=True)

        # Initialize monitor for this process
        monitor = SolarMonitor(excel_file)

        # Generate ceiling curve for this sheet
        ceiling_curve = monitor.get_ceiling_curve(sheet_name, export_image=True)
        results['ceiling_success'] = True
        results['ceiling_points'] = len(ceiling_curve)

        # Read and preprocess the sheet to get all unique dates
        df = pd.read_excel(excel_file, sheet_name=sheet_name)
        df = preprocess_excel_data(df)
        unique_dates = df['DATE'].unique()
        results['total_dates'] = len(unique_dates)

        # Process cloud cover indices in parallel for this sheet
        date_args = [(excel_file, sheet_name, date) for date in unique_dates]

        with ProcessPoolExecutor(max_workers=max_workers) as executor:
            futures = {executor.submit(process_cloud_cover_date, arg): arg[2]
                      for arg in date_args}

            for future in as_completed(futures):
                date, success, avg_value, error_msg = future.result()
                results['dates_processed'] += 1

                if success:
                    results['dates_success'] += 1
                else:
                    results['dates_failed'] += 1

    except Exception as e:
        results['error'] = str(e)

    return results


def main():
    """
    Main function to generate ceiling curves for all sheets and
    cloud cover index for every date in each sheet - in parallel.
    """
    excel_file = "data/Book4.xlsx"

    # Get CPU count for optimal parallelization
    cpu_count = multiprocessing.cpu_count()
    sheet_workers = max(1, cpu_count // 2)  # Half CPUs for sheets
    date_workers = max(2, cpu_count // 4)   # Remaining for dates within sheets

    print(f"Starting parallel processing...")
    print(f"System CPUs: {cpu_count}")
    print(f"Sheet workers: {sheet_workers}")
    print(f"Date workers per sheet: {date_workers}\n")

    # Get all sheet names
    monitor = SolarMonitor(excel_file)
    sheet_names = monitor.get_sheet_names()
    print(f"Found {len(sheet_names)} sheets in {excel_file}")
    print(f"Sheets: {sheet_names}\n")
    print(f"{'='*60}\n")

    # Prepare arguments for parallel processing
    sheet_args = [(excel_file, sheet_name, date_workers) for sheet_name in sheet_names]

    # Process sheets in parallel
    total_sheets = len(sheet_names)
    completed_sheets = 0

    with ProcessPoolExecutor(max_workers=sheet_workers) as executor:
        futures = {executor.submit(process_sheet, arg): arg[1] for arg in sheet_args}

        for future in as_completed(futures):
            sheet_name = futures[future]
            completed_sheets += 1

            try:
                result = future.result()

                print(f"[{completed_sheets}/{total_sheets}] Sheet: {result['sheet_name']}")

                if result['ceiling_success']:
                    print(f"  ✓ Ceiling curve: {result['ceiling_points']} points")
                else:
                    print(f"  ✗ Ceiling curve: Failed")

                if 'total_dates' in result:
                    print(f"  ✓ Cloud cover: {result['dates_success']}/{result['total_dates']} dates processed")
                    if result['dates_failed'] > 0:
                        print(f"  ✗ Failed dates: {result['dates_failed']}")

                if result['error']:
                    print(f"  ✗ Error: {result['error']}")

                print()

            except Exception as e:
                print(f"[{completed_sheets}/{total_sheets}] Sheet: {sheet_name}")
                print(f"  ✗ Unexpected error: {e}\n")

    print(f"{'='*60}")
    print(f"All processing completed!")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
