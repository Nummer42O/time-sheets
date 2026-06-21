# Time Sheets

Generate open document spreadsheet files for tracking working hours and overtime.
While these files are created by this script in the same directory, overtime values will be carried over between months.
Also, given a country and region code, regional holidays will be automatically added and "removed from the equation" (meaning they are essentially seen as "you've worked a full day").
A full workday is counted as 8 hours, while a workweek is 5x8h, so 40h (this is not (yet) configurable).

## Usage

For how to use the script/module, see the following:

```
usage: python3 -m time-sheets [-h] [--country CODE] [--region CODE] [--rollover ROLLOVERTIME] [--target MM-YYYY]
                   [--force] [--destination DIR] [--base-name NAME] [--log-level LEVEL]

options:
  -h, --help            Show this help message and exit.
  --country CODE, -c CODE
                        Select the country for which the holidays in the generated document are used.
  --region CODE, -r CODE
                        Optionally select the countries region for which the holidays in the generated
                        document are used.
  --rollover ROLLOVERTIME, -R ROLLOVERTIME
                        Roll over the time delta of last month into the current month.
  --target MM-YYYY, -t MM-YYYY
                        The month and year of the document to create.
  --force, --overwrite, -f
                        If the file for this month already exists, overwrite it instead of exiting with error.
  --destination DIR, -d DIR
                        The directory in which to store the new document. Also used to check for previous
                        documents.
  --base-name NAME, -n NAME
                        The base name of the time sheets. The resulting file will be named as follows: '<base-
                        name>-<month>-<year>.ods'
  --log-level LEVEL, -l LEVEL
                        The max level at which to show logs.
```

Example usage for Saxony (Germany): `python3 -m time-sheets -c DE -r SN -d "${XDG_DATA_HOME:-~/.local/share}"/time-sheets/`
