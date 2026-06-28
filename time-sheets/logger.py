#!/usr/bin/env python
# -*- coding: utf-8 -*-

import logging
import sys


DEFAULT_LOG_LEVEL = logging.INFO
LOG_LEVEL_CHOICES = tuple(logging._levelToName.keys()) + tuple(logging._levelToName.values())

def argToLogLevel(arg: str) -> int:
    maybeLevel = logging._nameToLevel.get(arg.upper(), None)
    if (maybeLevel is not None):
        return maybeLevel

    level = int(arg)
    if level not in logging._levelToName:
        raise ValueError(f"Invalid decimal representation of log level: {level}")

    return level

def makeLogger(level: int) -> logging.Logger:
    streamHandler = logging.StreamHandler(sys.stderr)
    streamHandler.setLevel(level)
    streamHandler.setFormatter(
        logging.Formatter('[%(asctime)s|%(levelname)s] %(filename)s:%(funcName)s:%(lineno)s: %(message)s')
    )

    logger = logging.getLogger("time-sheets")
    logger.addHandler(streamHandler)
    logger.setLevel(level)

    return logger