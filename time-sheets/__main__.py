#!/usr/bin/env python
# -*- coding: utf-8 -*-

# relative imports
from .cli import parseArgs
from .logger import makeLogger
from .document import DocumentHelper
from .constants import *

import sys


def main() -> int:
    args = parseArgs()
    logger = makeLogger(args.logLevel)

    dh = DocumentHelper(args.today, args.fileBaseName, args.destination)
    if (not args.overwrite and dh.checkCurrentMonthFileExists()):
        return 0;
    dh.init(logger, args.countryCode, args.regionCode)

    rolloverTime = args.rolloverTime
    if (rolloverTime is None and dh.hasPreviousMonth()):
        rolloverTime = dh.getRolloverTime()
    logger.debug(f"{rolloverTime = }")
    assert rolloverTime is not None

    table = dh.makeDocumentBase()
    currentMonthDates = dh.getCurrentMonthDates()
    logger.debug(
        f"current month contains {len(currentMonthDates)} elements "
        f"and goes from {currentMonthDates[0]} to {currentMonthDates[-1]}"
    )
    dh.getPreviousMonthInfos(currentMonthDates[0]);

    # NOTE: The last sunday is important as the month does not end on one most of the time.
    #       However, we put the summary there as it summarises the whole week.
    #       Thus is the month does not end on a sunday, we week will just need to be finished next month
    lastSunday = dh.getLastSunday(currentMonthDates)
    logger.debug(f"Last sunday is {lastSunday}.")

    # NOTE: starting at 2 because the first row is the header and these numbers
    #       are indexed from 1.
    nrRows = len(currentMonthDates)
    for rowNumber, date in enumerate(currentMonthDates, HEADER_OFFSET):
        logger.debug(f"{rowNumber} ({100.0 * (rowNumber - HEADER_OFFSET) / nrRows: 6.2f}%): {date}")
        row = dh.makeRowBase(date)
        ignoreThisDay = False

        if not dh.isInCurrentMonth(date):
            ignoreThisDay = dh.putPreviousMonthValues(row, date)
        else:
            ignoreThisDay = dh.putCurrentMonthValues(row, date)

        if ignoreThisDay:
            dh.putDummyTotal(row)
        else:
            dh.putTotalFormula(row, rowNumber)

        if (date <= lastSunday):
            if (dh.isWeekWorkHoursRow(date)):
                dh.putWeekWorkHours(row, rowNumber)
            elif (dh.isWeekOvertimeRow(date)):
                dh.putWeekOvertime(row, rowNumber)
            elif (dh.isOverallOvertimeRow(date)):
                previousSundayIndex = rowNumber - 7

                if (previousSundayIndex >= HEADER_OFFSET):
                    dh.putOverallOvertime(row, rowNumber)
                else:
                    dh.putOverallOvertimeWithRollover(row, rowNumber, rolloverTime)

        table.addElement(row)

    dh.save()
    ##################################### TMP #####################################
    with dh._currentFilePath.with_suffix(".xml").open("wb") as contentXml:
        contentXml.write(dh._currentFile.contentxml())
    ###############################################################################

    return 0

if __name__ == "__main__":
    try:
        sys.exit(main())
    except AssertionError as error:
        raise error
    except Exception as error:
        print("Error:", error, file=sys.stderr)
        sys.exit(1)