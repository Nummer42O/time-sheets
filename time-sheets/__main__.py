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
    if rolloverTime is None:
        rolloverTime = EQ_TIME_VALUE_NULL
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
        logger.info(f"row = {rowNumber} ({100.0 * (rowNumber - HEADER_OFFSET + 1) / nrRows: 6.2f}%): {date}")
        row = dh.makeRowBase(date)
        ignoreThisDay = False

        if not dh.isInCurrentMonth(date):
            logger.debug("Getting previous months entries.")
            ignoreThisDay = dh.putPreviousMonthValues(row, date)
        else:
            logger.debug("Preparing current months value entries.")
            ignoreThisDay = dh.putCurrentMonthValues(row, date)

        if ignoreThisDay:
            logger.debug("Current day is ignored with dummy 8h value.")
            dh.putDummyTotal(row)
        else:
            logger.debug("Generating totals formula")
            dh.putTotalFormula(row, rowNumber)

        if (date <= lastSunday):
            if (dh.isWeekWorkHoursRow(date)):
                logger.debug("Generating the weeks hours formula.")
                dh.putWeekWorkHours(row, rowNumber)
            elif (dh.isWeekOvertimeRow(date)):
                logger.debug("Generating the weeks overtime formula.")
                dh.putWeekOvertime(row, rowNumber)
            elif (dh.isOverallOvertimeRow(date)):
                previousSundayIndex = rowNumber - 7

                if (previousSundayIndex >= HEADER_OFFSET):
                    logger.debug("Generating the overall overtime formula.")
                    dh.putOverallOvertime(row, rowNumber)
                else:
                    logger.debug("Generating the overall overtime formula from rollover.")
                    dh.putOverallOvertimeWithRollover(row, rowNumber, rolloverTime)

        table.addElement(row)

    dh.save()
    return 0

if __name__ == "__main__":
    if (getattr(sys, "gettrace", lambda: None)() is None):
        try:
            sys.exit(main())
        except AssertionError as error:
            raise error
        except Exception as error:
            print("Error:", error, file=sys.stderr)
            sys.exit(1)
    else:
        main()