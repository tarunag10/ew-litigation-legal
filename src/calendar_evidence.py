"""Pinned, bounded calendar evidence. This is not evidence of court opening hours."""
from datetime import date

# Transcribed from GOV.UK England and Wales bank-holiday listing, 13 December
# 2026. Only the full calendar year below was checked; it is not a forecast
# beyond that interval. New proclamations can make a snapshot stale.
VERSION = 'govuk-england-wales-2027-checked-2026-12-13'
SOURCE = 'https://www.gov.uk/bank-holidays'
CHECKED_ON = date(2026, 12, 13)
START, END = date(2027, 1, 1), date(2027, 12, 31)
HOLIDAYS = frozenset(date.fromisoformat(d) for d in (
    '2027-01-01', '2027-03-26', '2027-03-29', '2027-05-03',
    '2027-05-31', '2027-08-30', '2027-12-27', '2027-12-28',
))
