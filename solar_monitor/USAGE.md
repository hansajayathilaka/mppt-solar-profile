# Solar Monitor TUI - Quick Start Guide

## What's New

The Solar Monitor now features a **professional TUI (Text User Interface)** built with the `rich` and `questionary` frameworks, providing:

✨ **Beautiful terminal interface** with colors, tables, and animations
🎯 **Interactive menus** with autocomplete and checkbox selection
📊 **Real-time progress indicators** with spinners and progress bars
🖼️ **Automatic image display** for generated visualizations
⚡ **Quick mode** for fast testing with defaults

## Quick Start

### 1. Run the TUI

```bash
python main.py
```

### 2. Choose an Option

```
What would you like to do?
❯ Full Analysis (Interactive)
  Quick Mode (Use defaults)
  View Available Accounts
  Exit
```

### 3. Follow the Interactive Workflow

The TUI guides you through:

**Step 1: Available Accounts**
- View all accounts in a formatted table

**Step 2: Select Reference Account**
- Type to search with autocomplete
- See location verification (lat/lon)

**Step 3: Select Nearby Accounts**
- Use spacebar to select multiple accounts
- Press Enter to confirm selection
- View location details for each account

**Step 4: Analysis Date**
- Enter date in M/D/YYYY format

**Step 5: Calculation Parameters**
- Set power parameter for distance weighting
- Optional: Set minimum distance threshold

**Step 6: Output Location**
- Specify output directory for results

**Review & Confirm**
- See configuration summary table
- Confirm to proceed

**Analysis Progress**
- Watch animated progress indicators
- See real-time status updates

**View Results**
- See error metrics in formatted table
- View 3 images sequentially with descriptions
- Images auto-open in system viewer

## Feature Comparison

### Full Analysis (Interactive)
- ✅ Step-by-step guided workflow
- ✅ Account autocomplete search
- ✅ Multi-account checkbox selection
- ✅ Location verification
- ✅ Custom parameters
- ✅ Configuration summary
- ✅ Sequential image viewing

### Quick Mode
- ✅ One-click operation
- ✅ Uses sensible defaults
- ✅ Fast testing
- ✅ Same analysis quality
- ✅ Results summary

## TUI Components

### Rich Framework Features

**Console Output**
- Colored text with markup syntax
- `[bold green]Success![/bold green]`
- `[cyan]Information[/cyan]`

**Panels**
```python
╭─────── Title ───────╮
│ Content with border │
╰─────────────────────╯
```

**Tables**
```python
╭──────────┬──────────╮
│ Column 1 │ Column 2 │
├──────────┼──────────┤
│ Data     │ Data     │
╰──────────┴──────────╯
```

**Progress Bars**
```python
⠋ Loading... ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ 100%
```

### Questionary Features

**Select Menu**
```
? What would you like to do?
❯ Option 1
  Option 2
  Option 3
```

**Checkbox Selection**
```
? Select accounts (spacebar to select)
❯ ◉ 302223405
  ◯ 303791906
  ◉ 300504809
```

**Autocomplete**
```
? Enter account: 303█
  303034105
  303117111
  303679607
```

**Confirmation**
```
? Proceed with analysis? (Y/n)
```

## Example Session

```bash
$ python main.py

╔═══════════════════════════════════════════════════════════════════╗
║           SOLAR MONITOR - Generation Profile Analysis             ║
╚═══════════════════════════════════════════════════════════════════╝

? What would you like to do? Full Analysis (Interactive)

═══ Step 1: Available Accounts ═══

             Available Accounts
╭────────────┬────────────┬────────────┬────────────╮
│ 300096808  │ 300460611  │ 300504809  │ ...        │
╰────────────┴────────────┴────────────┴────────────╯

═══ Step 2: Select Reference Account ═══

? Enter the reference account number: 303034105█

╭───────── Account 303034105 ─────────╮
│ Account:   303034105                │
│ Latitude:  6.787829                 │
│ Longitude: 79.894244                │
╰─────────────────────────────────────╯

═══ Step 3: Select Nearby Accounts ═══

? Select nearby accounts:
❯ ◉ 302223405
  ◉ 303791906
  ◉ 300504809
  ◉ 302597702

        Nearby Accounts
╭───────────┬──────────┬───────────┬─────────╮
│ Account   │ Latitude │ Longitude │ Status  │
├───────────┼──────────┼───────────┼─────────┤
│ 302223405 │ 6.800792 │ 79.882711 │ ✓ Found │
│ 303791906 │ 6.803792 │ 79.892856 │ ✓ Found │
│ ...       │ ...      │ ...       │ ...     │
╰───────────┴──────────┴───────────┴─────────╯

═══ Running Analysis ═══

⠋ Calculating estimated generation profile... ━━━━━━━ 100%
⠋ Calculating actual generation profile...    ━━━━━━━ 100%
⠋ Comparing profiles...                       ━━━━━━━ 100%

         Analysis Results
╭────────────────────────┬──────────────╮
│ Estimated Total Energy │ 45.1234 kWh  │
│ Actual Total Energy    │ 43.5678 kWh  │
│ Total Error            │ 1.56 kWh ... │
│ MAE                    │ 0.2345 kW    │
│ RMSE                   │ 0.3456 kW    │
│ MAPE                   │ 4.56%        │
╰────────────────────────┴──────────────╯

═══ Generating Visualizations ═══

⠋ Generating weighted cloud cover visualization...
⠋ Generating estimated generation profile...
⠋ Generating comparison visualization...

═══ Viewing Results ═══

╭───── 1/3: Weighted Cloud Cover Index ─────╮
│ ✓ Image saved: output/weighted_cloud...   │
│                                            │
│ This shows how cloud cover is calculated   │
│ from nearby accounts...                    │
╰────────────────────────────────────────────╯

Press Enter to continue...

[Image opens automatically]

╭──────────── Success ────────────╮
│ ✓ Analysis Complete!            │
│                                 │
│ All results saved to: output/   │
╰─────────────────────────────────╯
```

## Keyboard Shortcuts

### Main Menu
- `↑/↓` - Navigate options
- `Enter` - Select option

### Autocomplete
- Type to search
- `↑/↓` - Navigate suggestions
- `Enter` - Select

### Checkbox
- `Space` - Toggle selection
- `↑/↓` - Navigate items
- `Enter` - Confirm selection
- `a` - Select all
- `i` - Invert selection

### General
- `Ctrl+C` - Exit application
- `Enter` - Continue to next step

## Tips

1. **Use Autocomplete**: Start typing account numbers to quickly find them
2. **Quick Mode**: Use for testing with known-good defaults
3. **Check Locations**: Verify lat/lon before proceeding
4. **Save Output**: Images are saved even if display fails
5. **View Later**: Find all images in the output directory

## Troubleshooting

### "Input is not a terminal"
- Must run in an interactive terminal
- SSH: Ensure terminal supports ANSI colors
- Use: `python -i main.py` if needed

### Images Don't Open
- Images are still saved to output directory
- Manually open PNG files
- Check system default image viewer

### Account Not Found
- Verify account exists in `Separated_Accounts.xlsx`
- Check `selected_accounts.csv` has location data
- Use "View Available Accounts" to see all

## Advanced Usage

### Custom Quick Mode Config

Edit `main.py` to change defaults:

```python
quick_run_config = {
    'reference_sheet': "303034105",
    'nearby_sheets': ["302223405", "303791906", ...],
    'specific_date': "8/22/2025",
    'power': 1,
    'min_distance': None,
    'output_dir': "output"
}
```

### Batch Processing

For multiple analyses, modify `main.py` to loop through configurations.

## Support

For issues or questions:
- Check README.md for detailed documentation
- Review USAGE.md for usage examples
- Examine output logs for error messages
