# Solar Monitor - Generation Profile Analysis

A professional TUI (Text User Interface) application for analyzing and comparing solar generation profiles using weighted cloud cover estimation.

## Features

- 🎨 **Rich TUI Framework**: Beautiful terminal interface with colors, tables, and progress bars
- 📊 **Interactive Analysis**: Step-by-step guided workflow
- 🗺️ **Geographic Weighting**: Uses inverse distance weighting for cloud cover estimation
- 📈 **Comprehensive Metrics**: MAE, RMSE, MAPE, and error visualization
- 🖼️ **Auto Image Display**: Automatically opens generated plots
- ⚡ **Quick Mode**: Run with defaults for fast testing

## Installation

### Install Dependencies

```bash
pip install pandas numpy matplotlib openpyxl rich questionary
```

## Usage

### Interactive Mode (Recommended)

Run the TUI application:

```bash
python main.py
```

Or make it executable and run directly:

```bash
chmod +x main.py
./main.py
```

### Main Menu Options

1. **Full Analysis (Interactive)** - Guided step-by-step analysis
   - Select reference account from autocomplete list
   - Choose nearby accounts with checkbox interface
   - Set analysis parameters interactively
   - View results with automatic image display

2. **Quick Mode** - Run with default settings
   - Uses predefined reference account (303034105)
   - Uses predefined nearby accounts
   - Date: 8/22/2025
   - Power parameter: 1

3. **View Available Accounts** - Display all accounts in a formatted table

4. **Exit** - Quit the application

## Interactive Features

### Account Selection
- **Autocomplete**: Type to search for reference account
- **Checkbox Selection**: Use spacebar to select nearby accounts
- **Location Verification**: Displays lat/lon for each account

### Progress Indicators
- Spinner animations during calculations
- Progress bars for visualization generation
- Real-time status updates

### Results Display
- Rich formatted tables with color coding
- Automatic image viewer integration
- Sequential image viewing with descriptions

## Output Files

The tool generates three visualizations in the output directory:

1. **Weighted Cloud Cover** (`weighted_cloud_cover_*.png`)
   - Shows cloud cover from nearby accounts
   - Displays weighted average calculation
   - Includes geographic distribution map

2. **Estimated Generation Profile** (`estimated_generation_*.png`)
   - Shows estimated vs ceiling curve
   - Displays weighted cloud cover index
   - Shows total generation

3. **Generation Profile Comparison** (`comparison_*.png`)
   - Overlays estimated and actual profiles
   - Shows error plot (over/underestimation)
   - Displays all error metrics (MAE, RMSE, MAPE)

## Example Workflow

```
1. Start the TUI
   $ python main.py

2. Select "Full Analysis (Interactive)"

3. Choose reference account
   - View all available accounts in table
   - Type/select: 303034105

4. Select nearby accounts
   - Use spacebar to select multiple accounts
   - Press Enter to confirm

5. Enter analysis date
   - Format: M/D/YYYY (e.g., 8/22/2025)

6. Configure parameters
   - Power parameter for distance weighting
   - Optional minimum distance threshold

7. View results
   - Analysis summary table
   - Three visualizations displayed sequentially
   - All files saved to output directory
```

## Configuration

### Default Settings (Quick Mode)

```python
reference_sheet = "303034105"
nearby_sheets = ["302223405", "303791906", "300504809", "302597702"]
specific_date = "8/22/2025"
power = 1
output_dir = "output"
```

### Distance Weighting

The tool uses inverse distance weighting:

```
weight = 1 / distance^power
```

- **power = 1**: Linear weighting (default)
- **power = 2**: Quadratic weighting (more weight to closer accounts)

## Data Files Required

- `Separated_Accounts.xlsx` - Solar generation data
- `selected_accounts.csv` - Account location data (lat/lon)

## TUI Components

### Rich Framework Features
- **Console**: Colored output and formatting
- **Panels**: Bordered information boxes
- **Tables**: Formatted data display
- **Progress**: Animated progress indicators
- **Prompts**: Interactive user input

### Questionary Features
- **Select**: Menu-based selection
- **Checkbox**: Multi-select with spacebar
- **Autocomplete**: Type-ahead search
- **Confirm**: Yes/no prompts
- **Text**: Custom text input

## Error Metrics

The comparison analysis provides:

- **MAE** (Mean Absolute Error): Average magnitude of errors in kW
- **RMSE** (Root Mean Square Error): Weighted error magnitude in kW
- **MAPE** (Mean Absolute Percentage Error): Average error percentage
- **Total Error**: Sum of all errors in kWh
- **Relative Error**: Total error as percentage of actual generation

## Troubleshooting

### TUI Not Working
- Ensure you're running in an interactive terminal
- SSH users: Make sure terminal supports ANSI colors
- Windows users: Use Windows Terminal or PowerShell

### Missing Data
- Verify Excel file exists: `Separated_Accounts.xlsx`
- Verify CSV file exists: `selected_accounts.csv`
- Check account numbers exist in both files

### Image Display Issues
- Images are saved even if auto-display fails
- Manually open PNG files from output directory
- Check system has a default image viewer

## Project Structure

```
solar_monitor/
├── main.py                              # TUI application (entry point)
├── solar_monitor.py                     # Core monitoring class
├── weighted_cloud_cover.py              # Weighted cloud cover calculator
├── generation_profile_comparison.py     # Profile comparison and analysis
├── Separated_Accounts.xlsx              # Solar data
├── selected_accounts.csv                # Account locations
└── output/                              # Generated visualizations
```

## License

MIT License

## Author

Solar Monitor Analysis Tool
