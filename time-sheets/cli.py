#!/usr/bin/env python
# -*- coding: utf-8 -*-

from pydantic import BaseModel
import pathlib as fs
import argparse
import re
import holidays as hd
import datetime as dt
from dateutil import relativedelta as rd

from typing import cast

from .logger import argToLogLevel, LOG_LEVEL_CHOICES, DEFAULT_LOG_LEVEL
from .constants import *


class Arguments(BaseModel):
    countryCode: str | None
    regionCode: str
    rolloverTime: str | None
    today: dt.date
    overwrite: bool
    destination: fs.Path
    fileBaseName: str
    logLevel: int

class RolloverTimeAction(argparse.Action):
    ARG_OFF = "off"
    ARG_AUTO = "auto"

    timePattern: re.Pattern

    def __init__(self, nargs: int | str | None = None, **kwargs):
        assert nargs == 1 or nargs is None, f"invalid nargs: {nargs}"
        super().__init__(nargs=nargs, **kwargs)

        self.timePattern = re.compile(r"([+-]?[0-9]+):([0-9]{1,2}):([0-9]{1,2})")

    def __call__(self, _: argparse.ArgumentParser, namespace: Arguments, value: str, optionString: str = None):
        if (value == self.ARG_OFF):
            setattr(namespace, self.dest, EQ_TIME_VALUE_NULL)
        elif (value == self.ARG_AUTO):
            setattr(namespace, self.dest, None)
        else:
            timeMatch: re.Match | None = self.timePattern.match(value)
            if timeMatch is None:
                raise ValueError(f"Malformed value for {optionString or 'literal rollover time'}: {value}")
            hours, minutes, seconds = cast(list[str], timeMatch.groups())

            # NOTE: this essentially just tests if the values are a valid integer in range, the Parser handles the ValueError
            #       it may still be cleaner to rethrow the value error but meh
            int(hours)
            assert 0 <= int(minutes) <= 59, "Minutes value must be in the range 0..59"
            assert 0 <= int(seconds) <= 59, "Seconds value must be in the range 0..59"

            setattr(namespace, self.dest, EQ_TIME_VALUE(hours, minutes, seconds))

    def format_usage(self):
        return (
            f"Valid values for {self.option_strings[0]} are: {self.ARG_OFF}, {self.ARG_AUTO} or a time literal.\n"
            f"The format of the time literal is defined by the following regex pattern: {self.timePattern.pattern}\n"
             "In this format hours are unbounded but minutes and seconds must be in the range 0..59."
        )

def monthAndYearToDate(argument: str) -> dt.date:
    try:
        monthDiff = int(argument)
    except ValueError:
        pass
    else:
        return dt.date.today() + rd.relativedelta(months=monthDiff)

    return dt.datetime.strptime(
        argument, "%m-%Y"
    ).date()

def parseArgs() -> Arguments:
    supportedCountries = hd.list_supported_countries();
    supportedSubdivisions = set()
    for subdivisions in supportedCountries.values():
        supportedSubdivisions.update(subdivisions)

    defaultArgs = Arguments(
        countryCode=None, regionCode='',
        rolloverTime=None,
        today=dt.date.today(),
        overwrite=False,
        destination=fs.Path.home() / ".local" / "share" / "time-sheets",
        fileBaseName="time-sheet",
        logLevel=DEFAULT_LOG_LEVEL
    )

    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--country", "-c",
        action="store",
        type=type(defaultArgs.countryCode),
        choices=supportedCountries.keys(),
        default=defaultArgs.countryCode,
        metavar="CODE",
        dest="countryCode",
        help="Select the country for which the holidays in the generated document are used."
    )
    parser.add_argument(
        "--region", "-r",
        action="store",
        type=type(defaultArgs.regionCode),
        choices=supportedSubdivisions,
        default=defaultArgs.regionCode,
        required=False,
        metavar="CODE",
        dest="regionCode",
        help="Optionally select the countries region for which the holidays in the generated document are used."
    )
    parser.add_argument(
        "--rollover", "-R",
        action=RolloverTimeAction,
        default=defaultArgs.rolloverTime,
        dest="rolloverTime",
        help="Roll over the time delta of last month into the current month."
    )
    parser.add_argument(
        "--target", "-t",
        action="store",
        type=monthAndYearToDate,
        default=defaultArgs.today,
        metavar="MM-YYYY",
        dest="today",
        help="The month and year of the document to create."
    )
    parser.add_argument(
        "--force", "--overwrite", "-f",
        action="store_true",
        default=defaultArgs.overwrite,
        dest="overwrite",
        help="If the file for this month already exists, overwrite it instead of exiting with error."
    )
    parser.add_argument(
        "--destination", "-d",
        action="store",
        type=type(defaultArgs.destination),
        default=defaultArgs.destination,
        metavar="DIR",
        dest="destination",
        help="The directory in which to store the new document. Also used to check for previous documents."
    )
    parser.add_argument(
        "--base-name", "-n",
        action="store",
        type=type(defaultArgs.fileBaseName),
        default=defaultArgs.fileBaseName,
        metavar="NAME",
        dest="fileBaseName",
        help="The base name of the time sheets. The resulting file will be named as follows: '<base-name>-<month>-<year>.ods'"
    )
    parser.add_argument(
        "--log-level", "-l",
        action="store",
        type=argToLogLevel,
        choices=LOG_LEVEL_CHOICES,
        default=defaultArgs.logLevel,
        metavar="LEVEL",
        dest="logLevel",
        help="The max level at which to show logs."
    )

    arguments = parser.parse_args(namespace=defaultArgs)
    return arguments

