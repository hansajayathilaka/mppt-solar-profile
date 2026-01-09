"""
Data preprocessing utilities for cleaning and validating solar monitor data.
Handles duplicate removal, data validation, and standardization.
"""

import pandas as pd


def preprocess_excel_data(df):
    """
    Preprocess raw Excel data to ensure data quality and consistency.

    Handles:
    - Removing duplicate DATE+TIME combinations
    - Data validation
    - Type conversions

    Parameters:
    -----------
    df : pandas.DataFrame
        Raw dataframe from Excel file

    Returns:
    --------
    pandas.DataFrame
        Cleaned dataframe with duplicates removed
    """

    if df.empty:
        return df

    # Drop rows with empty or null TIME
    initial_count = len(df)
    df = df.dropna(subset=['TIME'])
    # Filter out empty strings
    df = df[df['TIME'].astype(str).str.strip() != '']
    
    if len(df) < initial_count:
        print(f"Info: Dropped {initial_count - len(df)} rows with missing or empty TIME.")
    
    # Create temporary TIME_OBJ and DATE_OBJ columns for duplicate detection
    df['TIME_OBJ'] = pd.to_datetime(df['TIME'], format='%H:%M:%S').dt.time
    df['DATE_OBJ'] = pd.to_datetime(df['DATE'], format='mixed', dayfirst=False).dt.date

    # Check for duplicates before removal
    duplicate_count = df.duplicated(subset=['DATE_OBJ', 'TIME_OBJ']).sum()
    if duplicate_count > 0:
        print(f"Info: Found {duplicate_count} duplicate DATE+TIME combinations, removing duplicates...")
        # Keep first occurrence of each DATE+TIME combination
        df = df.drop_duplicates(subset=['DATE_OBJ', 'TIME_OBJ'], keep='first')
        print(f"Info: Removed duplicates, data shape after: {df.shape}")

    return df


def preprocess_and_read_excel(excel_file, sheet_name):
    """
    Read Excel file and apply preprocessing in one step.

    Parameters:
    -----------
    excel_file : str
        Path to the Excel file
    sheet_name : str
        Name of the sheet to read

    Returns:
    --------
    pandas.DataFrame
        Cleaned dataframe
    """
    df = pd.read_excel(excel_file, sheet_name=sheet_name)
    return preprocess_excel_data(df)
