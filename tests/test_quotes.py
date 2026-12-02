"""The quote matcher: finding a quoted clause in the lines of a norm document and comparing numbers."""

import re

import pytest

from alquist_trace.citations.numbered import numbered_document, numbered_documents
from alquist_trace.citations.quotes import find, locate, missing_numbers, numbers, widen

LINES = [
    '# 4.2 Travel expenses',  # 1
    '',  # 2
    'The daily allowance is 744 EUR and the annual travel budget is 6 800 EUR.',  # 3
    'Flights need **two** approvals.',  # 4
    'A hotel night may cost at most 3,0 times the allowance.',  # 5
]


@pytest.mark.parametrize(
    'text, expected',
    [
        ('6 800 EUR', {'6800'}),  # thousands separator
        ('1 234 567 EUR', {'1234567'}),
        ('3,0 m', {'3'}),  # decimal comma, trailing zero
        ('2,0 m', {'2'}),  # '2,0' == '2.0' == '2'; '2,50' stays '2.50'
        ('7:00', {'7'}),  # time
        ('18,5 m2; 102 Room', {'18.5', '2', '102'}),  # a unit digit and the next table cell are not one number
    ],
)
def test_numbers_normalises_formats(text, expected):
    assert numbers(text) == expected


def test_locate_keeps_a_quote_found_in_the_cited_lines():
    assert locate('The daily allowance is 744 EUR', LINES, 3, 3) == (3, 3, 'The daily allowance is 744 EUR')


def test_locate_repairs_wrong_line_numbers():
    assert locate('A hotel night may cost at most 3,0 times', LINES, 1, 1)[:2] == (5, 5)


def test_locate_returns_the_norm_text_when_only_markdown_differs():
    assert locate('Flights need two approvals', LINES, 4, 4) == (4, 4, 'Flights need **two** approvals')


def test_locate_spans_several_lines():
    start, end, exact = locate('two** approvals. A hotel night', LINES, 4, 5)
    assert (start, end) == (4, 5) and exact == 'two** approvals.\nA hotel night'


def test_locate_accepts_a_near_verbatim_quote_and_returns_the_norm_text():
    span = locate('The daily allowence is 744 EUR and the annual travel', LINES, 3, 3)
    assert span and span[2].startswith('The daily allowance is 744 EUR')


def test_locate_returns_none_for_empty_short_or_invented_quotes():
    assert locate('', LINES, 1, 5) is None
    assert locate('ab', LINES, 1, 5) is None
    assert locate('Business class is allowed for all managers', LINES, 1, 5) is None


def test_find_is_fuzzy_only_on_request():
    text = 'The daily allowance is 744 EUR and the annual travel budget is 6 800 EUR.'
    quote = 'The daily allowence is 744 EUR and the annual travel'
    assert find(quote, text) is None
    assert find(quote, text, fuzzy=True).startswith('The daily allowance is 744 EUR')


def test_missing_numbers_are_those_in_no_quote():
    assert missing_numbers('The allowance is 750 EUR.', ['The daily allowance is 744 EUR']) == ['750']
    assert missing_numbers('Allowance 744 EUR, budget 6800 EUR.', ['allowance is 744 EUR', 'budget is 6 800 EUR']) == []
    assert missing_numbers('Height is 3 m.', []) == ['3']
    sections = re.compile(r'see\s+\d+(?:\.\d+)*')
    assert missing_numbers('At most 3,0 times, see 4.2.', ['most 3,0 times']) == ['4.2']
    assert missing_numbers('At most 3,0 times, see 4.2.', ['most 3,0 times'], ignore=sections) == []


def test_widen_takes_the_cited_lines_only_when_they_give_a_wanted_number():
    assert widen('the annual travel budget', LINES, 3, 3, {'6800'}) == LINES[2]
    assert widen('the annual travel budget', LINES, 3, 3, {'999'}) is None  # the lines do not give it either
    assert widen(LINES[2], LINES, 3, 3, {'6800'}) is None  # already the full lines
    assert widen('Flights need', LINES, 3, 5, {'3'}) == '\n'.join(LINES[2:5])
    assert widen('Flights need', LINES, 1, 5, {'3'}, max_lines=3) is None  # too long a range
    assert widen('x', LINES, 0, 1, {'4.2'}) == LINES[0]  # a range starting before line 1


def test_numbered_documents_for_a_prompt():
    assert numbered_document('03', 'travel.md', ['# A', '', 'B']) == '<document id="03" file="travel.md" lines="3">\n1│ # A\n2│ \n3│ B\n</document>'
    two = numbered_documents([('01', 'a.md', ['x']), ('02', 'b.md', ['y', 'z'])])
    assert two == '<document id="01" file="a.md" lines="1">\n1│ x\n</document>\n\n<document id="02" file="b.md" lines="2">\n1│ y\n2│ z\n</document>'
    assert numbered_documents([]) == ''
