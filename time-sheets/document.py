#!/usr/bin/env python
# -*- coding: utf-8 -*-

# misc
import pathlib as fs
import copy
import sys
import enum

# typing
from logging import Logger
from typing import Any, cast, Callable

# odf control
from odf import opendocument as od
from odf import (
    table, text, number, style, office, svg
)
from odf.namespaces import *

# time/date coordination
import datetime as dt
from dateutil import relativedelta as rd
import calendar as cl
import holidays as hd

# relative imports
from .constants import *


ElmAlias = Callable[..., od.Element]
QAttributes = list[tuple[str, str, str]]

class DocumentHelper:
    _logger: Logger
    _today: dt.date
    _calendar: cl.Calendar
    _holidays: hd.HolidayBase
    _currentFilePath: fs.Path
    _previousFilePath: fs.Path
    _currentFile: od.OpenDocument
    _previousFile: od.OpenDocument | None
    _previousMonthRows: dict[dt.date, list[od.Element]]

    # template elements
    _textCell: od.Element
    _dateCell: od.Element
    _timeCell: od.Element
    _worktimeTextCell: od.Element
    _overtimeTextCell: od.Element
    _overallOvertimeTextCell: od.Element
    _naTextCell: od.Element
    _emptyRow: od.Element

    ## public:

    def __init__(self, today: dt.date, fileBaseName: str, destinationDir: fs.Path):
        self._today = today
        previousMonth = self._today - rd.relativedelta(months=1)

        fileNameFormat = fileBaseName + "-{:02d}-{:04d}.ods"
        self._currentFilePath = destinationDir / fileNameFormat.format(self._today.month, self._today.year)
        self._previousFilePath = destinationDir / fileNameFormat.format(previousMonth.month, previousMonth.year)

    def checkCurrentMonthFileExists(self) -> bool:
        if not self._currentFilePath.exists():
            return False

        assert self._currentFilePath.is_file(), f"{self._currentFilePath} for {cl.month_name[self._today.month]} {self._today.year} exists but is not a regular file."
        return True

    def init(self, logger: Logger, countryCode: str, regionCode: str) -> bool:
        self._logger = logger
        self._calendar = cl.Calendar()
        if (countryCode is not None):
            self._holidays = hd.country_holidays(
                countryCode, regionCode or None, language=None
            )
        else:
            # when there is no country code given, we just put a dummy dict there
            self._holidays = {}

        self._makeTemplates()
        self._previousFile = self._getPreviousMonthsDocument()

    def getPreviousMonthInfos(self, firstRelevantDay: dt.date):
        if (self._previousFile is not None):
            self._previousMonthRows = self._getPreviousMonthRows(firstRelevantDay)
        else:
            self._previousMonthRows = {}

    def hasPreviousMonth(self) -> bool:
        return self._previousFile is not None

    def getRolloverTime(self):
        rawRolloverTime = self._getRawRolloverTime()
        if (rawRolloverTime is None):
            return EQ_TIME_VALUE_NULL
        else:
            return self._parseRawRolloverTime(rawRolloverTime)

    def makeDocumentBase(self) -> od.Element:
        self._currentFile = od.OpenDocumentSpreadsheet()

        self._addFontFaceDecls()
        self._addTableStyles()
        self._addNumberStyles()
        documentTable = self._setupTable()

        return documentTable

    @staticmethod
    def getPrevMonthNumber(monthNumber: int) -> int:
        return (monthNumber - 2) % 12 + 1;

    def getCurrentMonthDates(self) -> list[dt.date]:
        return [
            date for date in self._calendar.itermonthdates(self._today.year, self._today.month)
            if (date.month == self._today.month or
                date.month == self.getPrevMonthNumber(self._today.month))
        ]

    def getLastSunday(self, monthDates: list[dt.date]) -> dt.date:
        for day in monthDates[::-1]:
            if (self.isInCurrentMonth(day) and day.weekday() == cl.SUNDAY):
                return day

        self._logger.critical(f"Weird, there seems to be no sunday this whole month...")
        sys.exit(ExitCodes.SUM_TIN_WONG)

    def makeRowBase(self, date: dt.date) -> od.Element:
        return self._makeElmFrom(
            self._emptyRow,
            subElements=[
                self._makeTextCell(date.strftime("%A")),
                self._makeDateCell(date),
            ]
        )

    def isInCurrentMonth(self, date: dt.date) -> bool:
        return date.month == self._today.month

    def putPreviousMonthValues(self, row: od.Element, date: dt.date) -> bool:
        cells = self._previousMonthRows.get(date, None)

        if cells is not None:
            for cell in cells:
                row.addElement(self._makeElmFrom(cell))

            return self._isStringCell(cells[0])
        else:
            row.addElement(self._makeElmFrom(
                self._naTextCell,
                [
                    (TABLENS, "number-columns-repeated", "3")
                ]
            ))

            return True

    def putCurrentMonthValues(self, row: od.Element, date: dt.date) -> bool:
        holiday = self._holidays.get(date, None)

        if (holiday is not None):
            row.addElement(self._makeTextCell(holiday))
            row.addElement(self._makeElm(
                table.TableCell,
                [
                    (TABLENS, "number-columns-repeated", "2")
                ]
            ))

            return True
        else:
            row.addElement(self._makeElm(
                table.TableCell,
                [
                    (TABLENS, "number-columns-repeated", "3")
                ]
            ))

            return False

    def putDummyTotal(self, row: od.Element):
        row.addElement(self._makeElmFrom(
            self._timeCell,
            [
                (TABLENS, "time-value", TIME_VALUE_WORKDAY)
            ],
            [
                text.P(text="08:00:00")
            ]
        ))

    def putTotalFormula(self, row: od.Element, rowNumber: int):
        row.addElement(self._makeElmFrom(
            self._timeCell,
            [
                (TABLENS, "formula", EQ_TIME_TOTAL(rowNumber))
            ]
        ))

    def isWeekWorkHoursRow(self, date: dt.date) -> bool:
        return date.weekday() == cl.FRIDAY

    def putWeekWorkHours(self, row: od.Element, rowNumber: int):
        row.addElement(self._makeElmFrom(self._worktimeTextCell))
        row.addElement(self._makeElmFrom(
            self._timeCell,
            [
                (TABLENS, "formula", f"of:=SUM([.F{rowNumber - 4}:.F{rowNumber + 2}])")
            ]
        ))

    def isWeekOvertimeRow(self, date: dt.date) -> bool:
        return date.weekday() == cl.SATURDAY

    def putWeekOvertime(self, row: od.Element, rowNumber: int):
        row.addElement(self._makeElmFrom(self._overtimeTextCell))
        row.addElement(self._makeElmFrom(
            self._timeCell,
            [
                (TABLENS, "formula", f"of:=[.H{rowNumber - 1}] - {EQ_TIME_VALUE_WORKWEEK}")
            ]
        ))

    def isOverallOvertimeRow(self, date: dt.date) -> bool:
        return date.weekday() == cl.SUNDAY

    def putOverallOvertime(self, row: od.Element, rowNumber: int):
        row.addElement(self._makeElmFrom(self._overallOvertimeTextCell))
        row.addElement(self._makeElmFrom(
            self._timeCell,
            [
                (table.TABLENS, "formula", f"of:=[.H{rowNumber - 7}] + [.H{rowNumber - 1}]")
            ]
        ))

    def putOverallOvertimeWithRollover(self, row: od.Element, rowNumber: int, rolloverTime: str):
        row.addElement(self._makeElmFrom(self._overallOvertimeTextCell))
        row.addElement(self._makeElmFrom(
            self._timeCell,
            [
                (table.TABLENS, "formula", f"of:=[.H{rowNumber - 1}] + {rolloverTime}")
            ]
        ))

    def save(self):
        self._currentFile.save(self._currentFilePath)

    ## private:

    @staticmethod
    def _makeElm(elm: ElmAlias, qAttributes: QAttributes = [], subElements: list[od.Element] = []):
        newElm = elm(qattributes={(ns, name): value for ns, name, value in qAttributes})
        for subElm in subElements:
            newElm.addElement(subElm)
        return newElm

    @staticmethod
    def _makeElmFrom(origElm: od.Element, qAttributes: QAttributes = [], subElements: list[od.Element] = []):
        newElm = copy.deepcopy(origElm)
        for ns, name, value in qAttributes:
            newElm.setAttrNS(ns, name, value)
        for subElm in subElements:
            newElm.addElement(subElm)
        return newElm

    def _makeTemplates(self):
        self._textCell = self._makeElm(
            table.TableCell,
            [
                (OFFICENS, "value-type", "string"),
                (CALCEXTNS, "value-type", "string"),
            ]
        )
        self._dateCell = self._makeElm(
            table.TableCell,
            [
                (TABLENS, "style-name", DATE_STYLE),
                (OFFICENS, "value-type", "date"),
                (CALCEXTNS, "value-type", "date"),
            ]
        )
        self._timeCell = self._makeElm(
            table.TableCell,
            [
                (TABLENS, "style-name", UNCAPPED_HOURS_STYLE),
                (OFFICENS, "value-type", "time"),
                (CALCEXTNS, "value-type", "time"),
            ]
        )

        self._worktimeTextCell = self._makeTextCell(TEXT_WORKTIME_SUM)
        self._overtimeTextCell = self._makeTextCell(TEXT_OVERTIME)
        self._overallOvertimeTextCell = self._makeTextCell(TEXT_OVERALL_OVERTIME)
        self._naTextCell = self._makeTextCell("N/A")

        self._emptyRow = self._makeElm(
            table.TableRow,
            [
                (TABLENS, "style-name", TABLE_ROW_STYLE)
            ]
        )

    def _makeTextCell(self, txt: str) -> od.Element:
        return self._makeElmFrom(
            self._textCell,
            subElements=[
                text.P(text=txt)
            ]
        )

    def _makeDateCell(self, date: dt.date) -> od.Element:
        return self._makeElmFrom(
            self._dateCell,
            [
                (OFFICENS, "date-value", date.strftime(DATE_VALUE_FMT))
            ],
            [
                text.P(text=date.strftime(DATE_TEXT_FMT))
            ]
        )

    def _getPreviousMonthsDocument(self) -> od.OpenDocument | None:
        if (not self._previousFilePath.exists()):
            self._logger.debug(f"{self._previousFilePath} does not exist.")
            return None

        if (not self._previousFilePath.is_file()):
            self._logger.error(f"{self._previousFilePath} is not a regular file.")
            return None

        return od.load(self._previousFilePath)

    def _getRawRolloverTime(self) -> str | None:
        rows: list[od.Element] = self._previousFile.getElementsByType(table.TableRow)
        for row in rows[::-1]:
            cells: list[od.Element] = row.getElementsByType(table.TableCell)

            weekdayCell = cells[COLUMN_INDEX_WEEKDAY]
            weekdayCellTexts = weekdayCell.getElementsByType(text.P)
            assert (len(weekdayCellTexts) == 1), f"A weekday cell ({weekdayCell}) must have exactly one text paragraph (P) object."
            cellText = weekdayCellTexts[0]
            if (str(cellText) != cl.day_name[cl.SUNDAY]):
                continue

            # NOTE: this is just me being pedantic
            labelCell = cells[COLUMN_INDEX_LABELS]
            labelCellTexts = labelCell.getElementsByType(text.P)
            assert (len(labelCellTexts) == 1), f"A label cell ({labelCell}) must have exactly one text paragraph (P) object."
            cellText = labelCellTexts[0]
            assert (str(cellText) == TEXT_OVERALL_OVERTIME), f"A labexactly one text paragraph (P) object.el cell in a sunday row must have the text '{TEXT_OVERALL_OVERTIME}'"

            overallOvertimeCell = cells[COLUMN_INDEX_SUMMARY]
            return overallOvertimeCell.attributes.get((OFFICENS, "time-value"))

        self._logger.error("Scanned the whole previous month but found no rollover time... weird.")
        return None

    @staticmethod
    def _parseRawRolloverTime(raw: str) -> str:
        raw = raw.lstrip("PT")
        hours, rest = raw.split('H')
        minutes, seconds = rest.split('M')
        seconds = seconds.lstrip('S')

        return EQ_TIME_VALUE(hours, minutes, seconds)

    def _addFontFaceDecls(self):
        self._currentFile.fontfacedecls.addElement(self._makeElm(
            style.FontFace,
            [
                (STYLENS, "name", "Liberation Sans"),
                (SVGNS, "font-family", "&apos;Liberation Sans&apos;"),
                (STYLENS, "font-family-generic", "swiss"),
                (STYLENS, "font-pitch", "variable"),
            ]
        ))
        self._currentFile.fontfacedecls.addElement(self._makeElm(
            style.FontFace,
            [
                (STYLENS, "name", "Lohit Devanagari"),
                (SVGNS, "font-family", "&apos;Lohit Devanagari&apos;"),
                (STYLENS, "font-family-generic", "system"),
                (STYLENS, "font-pitch", "variable"),
            ]
        ))
        self._currentFile.fontfacedecls.addElement(self._makeElm(
            style.FontFace,
            [
                (STYLENS, "name", "Noto Sans CJK SC"),
                (SVGNS, "font-family", "&apos;Noto Sans CJK SC&apos;"),
                (STYLENS, "font-family-generic", "system"),
                (STYLENS, "font-pitch", "variable"),
            ]
        ))

    def _addTableStyles(self):
        tableColumnStyle = self._makeElm(
            style.Style,
            [
                (STYLENS, "name", TABLE_COLUMN_STYLE),
                (STYLENS, "family", "table-column")
            ],
            [
                self._makeElm(
                    style.TableColumnProperties,
                    [
                        (FONS, "break-before", "auto"),
                        (STYLENS, "column-width", COLUMN_WIDTH)
                    ]
                )
            ]
        )
        self._currentFile.automaticstyles.addElement(tableColumnStyle)

        tableRowStyle = self._makeElm(
            style.Style,
            [
                (STYLENS, "name", TABLE_ROW_STYLE),
                (STYLENS, "family", "table-row")
            ],
            [
                self._makeElm(
                    style.TableColumnProperties,
                    [
                        (FONS, "break-before", "auto"),
                        (STYLENS, "column-width", ROW_HEIGHT),
                        (STYLENS, "use-optimal-row-height", TRUE)
                    ]
                )
            ]
        )
        self._currentFile.automaticstyles.addElement(tableRowStyle)

        tableSheetStyle = self._makeElm(
            style.Style,
            [
                (STYLENS, "name", TABLE_SHEET_STYLE),
                (STYLENS, "family", "table"),
                (STYLENS, "master-page-name", "Default")
            ],
            [
                self._makeElm(
                    style.TableColumnProperties,
                    [
                        (TABLENS, "display", TRUE),
                        (STYLENS, "writing-mode", "lr-tb")
                    ]
                )
            ]
        )
        self._currentFile.automaticstyles.addElement(tableSheetStyle)

    def _addNumberStyles(self):
        # add style for dates
        self._currentFile.automaticstyles.addElement(self._makeElm(
            number.DateStyle,
            [
                (STYLENS, "name", DATE_STYLE + NUMBERSTYLE_SUFFIX),
                (NUMBERNS, "automatic-order", TRUE)
            ],
            [
                number.Day(style="long"),
                number.Text(text="."),
                number.Month(style="long"),
                number.Text(text="."),
                number.Year(),
                # number.Day(),
                # number.Text(text=". "),
                # number.Month(style="long", textual="true"),
                # number.Text(text=" "),
                # number.Year(style="long"),
            ]
        ))
        self._currentFile.automaticstyles.addElement(self._makeElm(
            style.Style,
            [
                (STYLENS, "name", DATE_STYLE),
                (STYLENS, "family", "table-cell"),
                (STYLENS, "parent-style-name", "Default"),
                (STYLENS, "data-style-name", DATE_STYLE + NUMBERSTYLE_SUFFIX)
            ]
        ))

        # add style for hours (capped at 24)
        self._currentFile.automaticstyles.addElement(self._makeElm(
            number.TimeStyle,
            [
                (STYLENS, "name", HOURS_STYLE + NUMBERSTYLE_SUFFIX)
            ],
            [
                number.Hours(style="long"),
                number.Text(text=':'),
                number.Minutes(style="long"),
                number.Text(text=':'),
                number.Seconds(style="long"),
            ]
        ))
        self._currentFile.automaticstyles.addElement(self._makeElm(
            style.Style,
            [
                (STYLENS, "name", HOURS_STYLE),
                (STYLENS, "family", "table-cell"),
                (STYLENS, "parent-style-name", "Default"),
                (STYLENS, "data-style-name", HOURS_STYLE + NUMBERSTYLE_SUFFIX)
            ]
        ))

        # add style for hours (uncapped)
        hourDiffTimeStyle = self._makeElm(
            number.TimeStyle,
            [
                (STYLENS, "name", UNCAPPED_HOURS_STYLE + NUMBERSTYLE_SUFFIX),
                (NUMBERNS, "truncate-on-overflow", FALSE)
            ],
            [
                number.Hours(style="long"),
                number.Text(text=':'),
                number.Minutes(style="long"),
                number.Text(text=':'),
                number.Seconds(style="long"),
            ]
        )
        self._currentFile.automaticstyles.addElement(hourDiffTimeStyle)
        self._currentFile.automaticstyles.addElement(self._makeElm(
            style.Style,
            [
                (STYLENS, "name", UNCAPPED_HOURS_STYLE),
                (STYLENS, "family", "table-cell"),
                (STYLENS, "parent-style-name", "Default"),
                (STYLENS, "data-style-name", UNCAPPED_HOURS_STYLE + NUMBERSTYLE_SUFFIX)
            ]
        ))

    def _setupTable(self) -> od.Element:
        assert (hasattr(self._currentFile, "spreadsheet")), "OpenDocumentSpreadsheet does not have spreadsheet attribute?!?!?"
        spreadsheet: od.Element = self._currentFile.spreadsheet

        spreadsheet.addElement(self._makeElm(
            table.CalculationSettings,
            [
                (TABLENS, "automatic-find-labels", FALSE),
                (TABLENS, "use-regular-expressions", FALSE),
                (TABLENS, "use-wildcards", TRUE)
            ]
        ))

        # documentTable = _getOne(spreadsheet, table.Table)
        documentTable = self._makeElm(
            table.Table,
            [
                # TODO: maybe find another name if we already have the chance?
                (TABLENS, "name", "Sheet1"),
                (TABLENS, "style-name", TABLE_SHEET_STYLE)
            ]
        )
        baseTableColumn = self._makeElm(
            table.TableColumn,
            [
                (TABLENS, "style-name", TABLE_COLUMN_STYLE)
            ]
        )

        # weekday column
        textColumn = self._makeElmFrom(
            baseTableColumn,
            [
                (TABLENS, "default-cell-style-name", DEFAULT_STYLE)
            ]
        )
        documentTable.addElement(textColumn)

        # date column
        documentTable.addElement(self._makeElmFrom(
            baseTableColumn,
            [
                (TABLENS, "default-cell-style-name", DATE_STYLE)
            ]
        ))

        # start & end time column
        documentTable.addElement(self._makeElmFrom(
            baseTableColumn,
            [
                (TABLENS, "default-cell-style-name", HOURS_STYLE),
                (TABLENS, "number-columns-repeated", "2"),
            ]
        ))

        # break and total time column
        unboundedHoursColumn = self._makeElmFrom(
            baseTableColumn,
            [
                (TABLENS, "default-cell-style-name", UNCAPPED_HOURS_STYLE),
            ]
        )
        documentTable.addElement(self._makeElmFrom(
            unboundedHoursColumn,
            [
                (TABLENS, "number-columns-repeated", "2")
            ]
        ))

        # summary label column
        # TODO: check if the deepcopy is even necessary here
        documentTable.addElement(copy.deepcopy(textColumn))

        # summary value column
        documentTable.addElement(copy.deepcopy(unboundedHoursColumn))

        # table content header
        documentTable.addElement(self._makeElmFrom(
            self._emptyRow,
            subElements=[
                self._makeTextCell("Weekday"),
                self._makeTextCell("Date"),
                self._makeTextCell("Start Time"),
                self._makeTextCell("End Time"),
                self._makeTextCell("Break Time"),
                self._makeTextCell("Summary"),
            ]
        ))

        spreadsheet.addElement(documentTable)

        return documentTable

    def _fromString(self, date: str) -> dt.date:
        try:
            return dt.datetime.strptime(date, DATE_VALUE_FMT).date()
        except ValueError as error:
            self._logger.critical(f"Failed to parse date '{date}': {error}")
            sys.exit(ExitCodes.SUM_TIN_WONG)

    def _getPreviousMonthRows(self, firstRelevantDay: dt.date) -> dict[dt.date, list[od.Element]]:
        previousMonthRows: dict[dt.date, list[od.Element]] = {}

        # TODO: this whole thing still assumes all cells to be filled properly
        #       however, there can be columnspans

        tableRows: list[od.Element] = self._previousFile.getElementsByType(table.TableRow)
        # NOTE: this little hack inverts the what remains of the list when you
        #       leave out the first element
        for row in tableRows[:0:-1]:
            cells: list[od.Element] = row.getElementsByType(table.TableCell)

            dateCell = cells[COLUMN_INDEX_DATE]
            dateString = dateCell.attributes.get((OFFICENS, "date-value"), None)
            if (dateString is None):
                self._logger.debug("Encountered cell with no office:date-value attribute.")
                continue

            date = self._fromString(dateString)
            startCell = cells[COLUMN_INDEX_START_TIME]
            if (date >= firstRelevantDay and
                (TABLENS, "number-columns-repeated") not in startCell.attributes):
                previousMonthRows[date] = cells[COLUMN_INDEX_START_TIME:COLUMN_INDEX_BREAK_TIME+1] # start, end, break

        return previousMonthRows

    @staticmethod
    def _isStringCell(cell: od.Element) -> bool:
        officeNsValueType: str | None = cell.attributes.get((OFFICENS, "value-type"), None)
        return officeNsValueType is not None and officeNsValueType == "string"
