import pathlib as _fs
import enum as _enum


# misc
WS_DIR = _fs.Path(__file__).parents[1]
HEADER_OFFSET = 2
COLUMN_WIDTH = "1.22in"
ROW_HEIGHT = "0.178in"
TRUE = "true"
FALSE = "false"
DATE_VALUE_FMT = "%Y-%m-%d"
DATE_TEXT_FMT = "%d.%m.%Y"

# style names, etc.
DEFAULT_STYLE = "Default"
STYLE_PREFIX = "timesheets-"

TABLE_COLUMN_STYLE = STYLE_PREFIX + "table-column-style"
TABLE_ROW_STYLE = STYLE_PREFIX + "table-row-style"
TABLE_SHEET_STYLE = STYLE_PREFIX + "table-sheet-style"

DATE_STYLE = STYLE_PREFIX + "date-style"
HOURS_STYLE = STYLE_PREFIX + "hours-style"
UNCAPPED_HOURS_STYLE = STYLE_PREFIX + "uncapped-hours-style"
NUMBERSTYLE_SUFFIX = "-number-style"

# column indices
(
    COLUMN_INDEX_WEEKDAY, COLUMN_INDEX_DATE, COLUMN_INDEX_START_TIME,
    COLUMN_INDEX_END_TIME, COLUMN_INDEX_BREAK_TIME
) = range(5)
# NOTE: this works around TableRows having different ammounts of TableCells
#       when some of them are marked as spanning multiple columns
COLUMN_INDEX_TOTAL_TIME = -3
COLUMN_INDEX_LABELS = -2
COLUMN_INDEX_SUMMARY = -1

# additional namespaces
CALCEXTNS = "urn:org:documentfoundation:names:experimental:calc:xmlns:calcext:1.0"
# FONS = "urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0"

# text literals
TEXT_WORKTIME_SUM = "Worktime:"
TEXT_OVERTIME = "Overtime:"
TEXT_OVERALL_OVERTIME = "Overall Overtime:"

# equation literals
EQ_TIME_VALUE = \
    lambda hours, minutes, seconds: f"TIME({hours}; {minutes}; {seconds})"
EQ_TIME_VALUE_NULL      = EQ_TIME_VALUE(0, 0, 0)
TIME_VALUE_WORKDAY   = "PT08H00M00S"
# NOTE: haha you thought it would be EQ_TIME_VALUE(40, 0, 0). eh?
#       jokes on you, that does not work
#       (reason being that TIME() stores fractions per day, not actual values)
EQ_TIME_VALUE_WORKWEEK  = "\"40:00\""
EQ_TIME_TOTAL           = \
    lambda row: f"of:=[.D{row}]-[.C{row}]-[.E{row}]"

class ExitCodes(_enum.Enum):
    OK = _enum.auto()
    INVALID_FILE = _enum.auto()
    MALFORMED_FILE = _enum.auto()
    SUM_TIN_WONG = _enum.auto()
